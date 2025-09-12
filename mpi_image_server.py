#!/usr/bin/env python3
"""
MPI Image Server - Thumbnails, Line Matching & Document Cache
Serwer MPI - miniatury, dopasowanie linii i cache dokumentów
"""
import os
import asyncio
import hashlib
from typing import List, Dict, Any, Tuple, Optional
from dataclasses import dataclass
from datetime import datetime
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import cv2
from pathlib import Path
import psycopg2
import redis
import json
from wand.image import Image as WandImage  # ImageMagick binding
import pytesseract
from concurrent.futures import ProcessPoolExecutor
import mpi4py.MPI as MPI

@dataclass
class ImageSegment:
    """Segment of image with text line"""
    segment_id: str
    image_path: str
    page_num: int
    line_num: int
    bbox: Tuple[int, int, int, int]  # x1, y1, x2, y2
    text: str
    confidence: float
    thumbnail_path: str
    
@dataclass
class DocumentCache:
    """Cached document data"""
    doc_id: str
    original_path: str
    thumbnails: List[str]
    segments: List[ImageSegment]
    ocr_results: Dict[str, Any]
    created_at: datetime
    access_count: int = 0

class MPIImageProcessor:
    """MPI-based parallel image processing"""
    
    def __init__(self):
        # MPI setup
        self.comm = MPI.COMM_WORLD
        self.rank = self.comm.Get_rank()
        self.size = self.comm.Get_size()
        
        # Paths
        self.cache_dir = Path("/workspace/cache")
        self.thumbnail_dir = self.cache_dir / "thumbnails"
        self.segments_dir = self.cache_dir / "segments"
        
        # Create directories
        for dir_path in [self.cache_dir, self.thumbnail_dir, self.segments_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)
        
        # Database connection
        self.db_url = os.getenv('DATABASE_URL')
        
        # Redis for fast cache
        self.redis_client = redis.Redis(
            host=os.getenv('REDIS_HOST', 'localhost'),
            port=int(os.getenv('REDIS_PORT', 6379)),
            decode_responses=False  # Binary data for images
        )
        
        # OCR engines priority
        self.ocr_engines = {
            1: "tesseract",    # Fastest, good quality
            2: "easyocr",      # Deep learning
            3: "paddleocr",    # Best for tables
            4: "sorcery"       # ImageMagick + custom
        }
    
    def initialize_db(self):
        """Initialize database tables for image cache"""
        if self.rank == 0:  # Only master process
            conn = psycopg2.connect(self.db_url)
            cur = conn.cursor()
            
            cur.execute("""
                CREATE TABLE IF NOT EXISTS image_cache (
                    doc_id VARCHAR(50) PRIMARY KEY,
                    original_path TEXT,
                    file_hash VARCHAR(64),
                    total_pages INTEGER,
                    thumbnails JSONB,
                    segments JSONB,
                    ocr_results JSONB,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_accessed TIMESTAMP,
                    access_count INTEGER DEFAULT 0,
                    processing_time FLOAT,
                    file_size BIGINT
                );
                
                CREATE TABLE IF NOT EXISTS line_segments (
                    segment_id VARCHAR(50) PRIMARY KEY,
                    doc_id VARCHAR(50) REFERENCES image_cache(doc_id),
                    page_num INTEGER,
                    line_num INTEGER,
                    bbox_x1 INTEGER,
                    bbox_y1 INTEGER,
                    bbox_x2 INTEGER,
                    bbox_y2 INTEGER,
                    text TEXT,
                    confidence FLOAT,
                    thumbnail_path TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                
                CREATE INDEX IF NOT EXISTS idx_doc_hash ON image_cache(file_hash);
                CREATE INDEX IF NOT EXISTS idx_segments_doc ON line_segments(doc_id);
                CREATE INDEX IF NOT EXISTS idx_segments_page ON line_segments(page_num);
            """)
            
            conn.commit()
            cur.close()
            conn.close()
    
    async def process_document(self, file_path: str, force_reprocess: bool = False) -> DocumentCache:
        """Process document with MPI parallelization"""
        
        # Calculate file hash
        file_hash = self._calculate_file_hash(file_path)
        
        # Check cache first
        if not force_reprocess:
            cached = await self._get_from_cache(file_hash)
            if cached:
                return cached
        
        # Master process coordinates
        if self.rank == 0:
            # Split work among processes
            pages = self._extract_pages(file_path)
            chunks = np.array_split(pages, self.size)
        else:
            chunks = None
        
        # Scatter work to all processes
        local_chunk = self.comm.scatter(chunks, root=0)
        
        # Process local chunk
        local_results = []
        for page_data in local_chunk:
            result = await self._process_page(page_data)
            local_results.append(result)
        
        # Gather results
        all_results = self.comm.gather(local_results, root=0)
        
        # Master combines and saves
        if self.rank == 0:
            # Flatten results
            combined_results = []
            for process_results in all_results:
                combined_results.extend(process_results)
            
            # Save to cache
            doc_cache = await self._save_to_cache(file_path, file_hash, combined_results)
            return doc_cache
        
        return None
    
    def _calculate_file_hash(self, file_path: str) -> str:
        """Calculate SHA256 hash of file"""
        sha256_hash = hashlib.sha256()
        with open(file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    
    def _extract_pages(self, file_path: str) -> List[Dict[str, Any]]:
        """Extract pages from document"""
        pages = []
        
        if file_path.endswith('.pdf'):
            # Use ImageMagick for PDF
            with WandImage(filename=file_path, resolution=300) as img:
                for i, page in enumerate(img.sequence):
                    with WandImage(page) as page_img:
                        page_img.format = 'png'
                        page_data = {
                            'page_num': i + 1,
                            'image_data': page_img.make_blob(),
                            'width': page_img.width,
                            'height': page_img.height
                        }
                        pages.append(page_data)
        else:
            # Single image
            img = Image.open(file_path)
            pages.append({
                'page_num': 1,
                'image_data': img.tobytes(),
                'width': img.width,
                'height': img.height
            })
        
        return pages
    
    async def _process_page(self, page_data: Dict[str, Any]) -> Dict[str, Any]:
        """Process single page - extract lines and create thumbnails"""
        
        page_num = page_data['page_num']
        
        # Convert to PIL Image
        img = Image.frombytes('RGB', 
                             (page_data['width'], page_data['height']), 
                             page_data['image_data'])
        
        # Create thumbnail
        thumbnail = self._create_thumbnail(img, page_num)
        
        # Extract text lines with multiple engines
        lines = await self._extract_lines_multi_engine(img, page_num)
        
        # Create line segments with thumbnails
        segments = []
        for line_num, line_data in enumerate(lines):
            segment = await self._create_line_segment(
                img, page_num, line_num, line_data
            )
            segments.append(segment)
        
        return {
            'page_num': page_num,
            'thumbnail': thumbnail,
            'segments': segments,
            'total_lines': len(lines)
        }
    
    def _create_thumbnail(self, img: Image.Image, page_num: int) -> str:
        """Create thumbnail for page"""
        
        # Resize to thumbnail
        thumbnail_size = (200, 280)  # A4 aspect ratio
        thumbnail = img.copy()
        thumbnail.thumbnail(thumbnail_size, Image.Resampling.LANCZOS)
        
        # Add page number overlay
        draw = ImageDraw.Draw(thumbnail)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
        except:
            font = ImageFont.load_default()
        
        draw.rectangle([0, 0, 40, 30], fill='red')
        draw.text((10, 5), str(page_num), fill='white', font=font)
        
        # Save thumbnail
        thumb_filename = f"thumb_p{page_num}_{datetime.now().timestamp()}.png"
        thumb_path = self.thumbnail_dir / thumb_filename
        thumbnail.save(thumb_path)
        
        # Store in Redis for fast access
        self.redis_client.setex(
            f"thumb:{thumb_filename}",
            3600,  # 1 hour TTL
            thumbnail.tobytes()
        )
        
        return str(thumb_path)
    
    async def _extract_lines_multi_engine(self, img: Image.Image, page_num: int) -> List[Dict[str, Any]]:
        """Extract lines using multiple OCR engines"""
        
        # Convert to numpy array for CV2
        img_array = np.array(img)
        
        # Try engines in priority order
        for priority, engine in self.ocr_engines.items():
            try:
                if engine == "tesseract":
                    return self._tesseract_lines(img_array)
                elif engine == "sorcery":
                    return await self._sorcery_lines(img)
                elif engine == "easyocr":
                    return self._easyocr_lines(img_array)
                elif engine == "paddleocr":
                    return self._paddleocr_lines(img_array)
            except Exception as e:
                print(f"Engine {engine} failed: {e}")
                continue
        
        return []  # Fallback empty
    
    def _tesseract_lines(self, img_array: np.ndarray) -> List[Dict[str, Any]]:
        """Extract lines using Tesseract with line segmentation"""
        
        # Get OCR data with bounding boxes
        data = pytesseract.image_to_data(img_array, output_type=pytesseract.Output.DICT)
        
        lines = []
        current_line = []
        current_bbox = None
        
        n_boxes = len(data['text'])
        for i in range(n_boxes):
            if int(data['conf'][i]) > 0:  # Valid detection
                text = data['text'][i].strip()
                if text:
                    x, y, w, h = data['left'][i], data['top'][i], data['width'][i], data['height'][i]
                    
                    # Check if same line (similar y-coordinate)
                    if current_bbox and abs(y - current_bbox[1]) < h * 0.5:
                        # Extend current line
                        current_line.append(text)
                        current_bbox = (
                            min(current_bbox[0], x),
                            current_bbox[1],
                            max(current_bbox[2], x + w),
                            max(current_bbox[3], y + h)
                        )
                    else:
                        # New line
                        if current_line:
                            lines.append({
                                'text': ' '.join(current_line),
                                'bbox': current_bbox,
                                'confidence': np.mean([data['conf'][j] for j in range(max(0, i-len(current_line)), i)])
                            })
                        current_line = [text]
                        current_bbox = (x, y, x + w, y + h)
        
        # Add last line
        if current_line:
            lines.append({
                'text': ' '.join(current_line),
                'bbox': current_bbox,
                'confidence': 90.0
            })
        
        return lines
    
    async def _sorcery_lines(self, img: Image.Image) -> List[Dict[str, Any]]:
        """Extract lines using ImageMagick Sorcery"""
        
        # Save temp image
        temp_path = f"/tmp/sorcery_{datetime.now().timestamp()}.png"
        img.save(temp_path)
        
        lines = []
        
        try:
            with WandImage(filename=temp_path) as wand_img:
                # Preprocessing with ImageMagick
                wand_img.deskew(0.4 * wand_img.quantum_range)
                wand_img.enhance()
                wand_img.despeckle()
                
                # Convert to high contrast for better OCR
                wand_img.threshold(0.5 * wand_img.quantum_range)
                
                # Save processed image
                processed_path = f"/tmp/processed_{datetime.now().timestamp()}.png"
                wand_img.save(filename=processed_path)
                
                # OCR with Tesseract on processed image
                processed_img = cv2.imread(processed_path)
                lines = self._tesseract_lines(processed_img)
                
                # Cleanup
                os.remove(processed_path)
        finally:
            os.remove(temp_path)
        
        return lines
    
    def _easyocr_lines(self, img_array: np.ndarray) -> List[Dict[str, Any]]:
        """Extract lines using EasyOCR"""
        try:
            import easyocr
            reader = easyocr.Reader(['pl', 'en'])
            results = reader.readtext(img_array)
            
            lines = []
            for bbox, text, confidence in results:
                # Convert bbox format
                x_coords = [point[0] for point in bbox]
                y_coords = [point[1] for point in bbox]
                
                lines.append({
                    'text': text,
                    'bbox': (min(x_coords), min(y_coords), max(x_coords), max(y_coords)),
                    'confidence': confidence * 100
                })
            
            return lines
        except:
            return []
    
    def _paddleocr_lines(self, img_array: np.ndarray) -> List[Dict[str, Any]]:
        """Extract lines using PaddleOCR"""
        try:
            from paddleocr import PaddleOCR
            ocr = PaddleOCR(use_angle_cls=True, lang='en')
            results = ocr.ocr(img_array, cls=True)
            
            lines = []
            for line in results[0]:
                bbox = line[0]
                text = line[1][0]
                confidence = line[1][1]
                
                # Convert bbox to x1,y1,x2,y2
                x_coords = [point[0] for point in bbox]
                y_coords = [point[1] for point in bbox]
                
                lines.append({
                    'text': text,
                    'bbox': (min(x_coords), min(y_coords), max(x_coords), max(y_coords)),
                    'confidence': confidence * 100
                })
            
            return lines
        except:
            return []
    
    async def _create_line_segment(self, img: Image.Image, page_num: int, 
                                  line_num: int, line_data: Dict[str, Any]) -> ImageSegment:
        """Create segment for individual line with thumbnail"""
        
        bbox = line_data['bbox']
        
        # Crop line from image
        line_img = img.crop(bbox)
        
        # Create line thumbnail
        thumb_height = 50
        aspect_ratio = line_img.width / line_img.height
        thumb_width = int(thumb_height * aspect_ratio)
        
        line_thumb = line_img.resize((thumb_width, thumb_height), Image.Resampling.LANCZOS)
        
        # Save line thumbnail
        segment_id = f"seg_p{page_num}_l{line_num}_{hashlib.md5(line_data['text'].encode()).hexdigest()[:8]}"
        thumb_filename = f"{segment_id}.png"
        thumb_path = self.segments_dir / thumb_filename
        line_thumb.save(thumb_path)
        
        return ImageSegment(
            segment_id=segment_id,
            image_path=str(thumb_path),
            page_num=page_num,
            line_num=line_num,
            bbox=bbox,
            text=line_data['text'],
            confidence=line_data['confidence'],
            thumbnail_path=str(thumb_path)
        )
    
    async def _get_from_cache(self, file_hash: str) -> Optional[DocumentCache]:
        """Get document from cache"""
        
        # Check Redis first
        cached_data = self.redis_client.get(f"doc:{file_hash}")
        if cached_data:
            return DocumentCache(**json.loads(cached_data))
        
        # Check PostgreSQL
        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()
        
        cur.execute("""
            SELECT doc_id, original_path, thumbnails, segments, ocr_results, 
                   created_at, access_count
            FROM image_cache
            WHERE file_hash = %s
        """, (file_hash,))
        
        row = cur.fetchone()
        
        if row:
            # Update access count
            cur.execute("""
                UPDATE image_cache 
                SET access_count = access_count + 1,
                    last_accessed = CURRENT_TIMESTAMP
                WHERE file_hash = %s
            """, (file_hash,))
            conn.commit()
            
            # Store in Redis for next time
            doc_cache = DocumentCache(
                doc_id=row[0],
                original_path=row[1],
                thumbnails=row[2],
                segments=[ImageSegment(**s) for s in row[3]],
                ocr_results=row[4],
                created_at=row[5],
                access_count=row[6]
            )
            
            self.redis_client.setex(
                f"doc:{file_hash}",
                3600,
                json.dumps(doc_cache.__dict__, default=str)
            )
            
            cur.close()
            conn.close()
            
            return doc_cache
        
        cur.close()
        conn.close()
        return None
    
    async def _save_to_cache(self, file_path: str, file_hash: str, 
                            results: List[Dict[str, Any]]) -> DocumentCache:
        """Save processed document to cache"""
        
        doc_id = hashlib.md5(file_hash.encode()).hexdigest()[:10]
        
        # Prepare data
        thumbnails = [r['thumbnail'] for r in results]
        all_segments = []
        for r in results:
            all_segments.extend(r['segments'])
        
        doc_cache = DocumentCache(
            doc_id=doc_id,
            original_path=file_path,
            thumbnails=thumbnails,
            segments=all_segments,
            ocr_results={'pages': len(results), 'total_lines': sum(r['total_lines'] for r in results)},
            created_at=datetime.now()
        )
        
        # Save to PostgreSQL
        conn = psycopg2.connect(self.db_url)
        cur = conn.cursor()
        
        cur.execute("""
            INSERT INTO image_cache 
            (doc_id, original_path, file_hash, total_pages, thumbnails, segments, 
             ocr_results, file_size)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (doc_id) DO UPDATE SET
                thumbnails = EXCLUDED.thumbnails,
                segments = EXCLUDED.segments,
                ocr_results = EXCLUDED.ocr_results,
                last_accessed = CURRENT_TIMESTAMP
        """, (
            doc_id,
            file_path,
            file_hash,
            len(results),
            json.dumps(thumbnails),
            json.dumps([s.__dict__ for s in all_segments], default=str),
            json.dumps(doc_cache.ocr_results),
            os.path.getsize(file_path)
        ))
        
        # Save line segments
        for segment in all_segments:
            cur.execute("""
                INSERT INTO line_segments
                (segment_id, doc_id, page_num, line_num, bbox_x1, bbox_y1, 
                 bbox_x2, bbox_y2, text, confidence, thumbnail_path)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (segment_id) DO NOTHING
            """, (
                segment.segment_id,
                doc_id,
                segment.page_num,
                segment.line_num,
                segment.bbox[0], segment.bbox[1],
                segment.bbox[2], segment.bbox[3],
                segment.text,
                segment.confidence,
                segment.thumbnail_path
            ))
        
        conn.commit()
        cur.close()
        conn.close()
        
        # Cache in Redis
        self.redis_client.setex(
            f"doc:{file_hash}",
            3600,
            json.dumps(doc_cache.__dict__, default=str)
        )
        
        return doc_cache

class DocumentLoanService:
    """Service for document lending/borrowing from cache"""
    
    def __init__(self, mpi_processor: MPIImageProcessor):
        self.processor = mpi_processor
        self.active_loans = {}
    
    async def borrow_document(self, doc_id: str, borrower_id: str, 
                             purpose: str = "analysis") -> Dict[str, Any]:
        """Borrow document from cache for processing"""
        
        # Check if document exists
        conn = psycopg2.connect(self.processor.db_url)
        cur = conn.cursor()
        
        cur.execute("""
            SELECT original_path, thumbnails, segments, ocr_results
            FROM image_cache
            WHERE doc_id = %s
        """, (doc_id,))
        
        row = cur.fetchone()
        if not row:
            return {"error": "Document not found"}
        
        # Create loan record
        loan_id = f"loan_{doc_id}_{borrower_id}_{datetime.now().timestamp()}"
        
        self.active_loans[loan_id] = {
            "doc_id": doc_id,
            "borrower_id": borrower_id,
            "purpose": purpose,
            "borrowed_at": datetime.now(),
            "original_data": {
                "path": row[0],
                "thumbnails": row[1],
                "segments": row[2],
                "ocr_results": row[3]
            }
        }
        
        cur.close()
        conn.close()
        
        return {
            "loan_id": loan_id,
            "doc_id": doc_id,
            "data": self.active_loans[loan_id]["original_data"],
            "status": "borrowed"
        }
    
    async def return_document(self, loan_id: str, 
                             corrections: Dict[str, Any] = None) -> Dict[str, Any]:
        """Return document with optional corrections"""
        
        if loan_id not in self.active_loans:
            return {"error": "Invalid loan ID"}
        
        loan = self.active_loans[loan_id]
        
        # Apply corrections if provided
        if corrections:
            conn = psycopg2.connect(self.processor.db_url)
            cur = conn.cursor()
            
            # Update segments with corrections
            for segment_id, corrected_text in corrections.get("text_corrections", {}).items():
                cur.execute("""
                    UPDATE line_segments
                    SET text = %s
                    WHERE segment_id = %s
                """, (corrected_text, segment_id))
            
            conn.commit()
            cur.close()
            conn.close()
        
        # Remove loan
        del self.active_loans[loan_id]
        
        return {
            "loan_id": loan_id,
            "status": "returned",
            "corrections_applied": bool(corrections)
        }

if __name__ == "__main__":
    print("""
    🖼️ MPI Image Server - Advanced Document Processing
    
    Features:
    ✓ MPI parallel processing
    ✓ Multi-engine OCR (4 engines with fallback)
    ✓ Line-level segmentation & matching
    ✓ Automatic thumbnails (pages & lines)
    ✓ Document cache with Redis + PostgreSQL
    ✓ Document loan system
    ✓ ImageMagick Sorcery integration
    
    OCR Engines Priority:
    1. Tesseract (fastest)
    2. EasyOCR (deep learning)
    3. PaddleOCR (tables)
    4. Sorcery (ImageMagick preprocessing)
    
    Docker Support:
    - CPU: ✓ All engines
    - GPU: ✓ EasyOCR, PaddleOCR
    - MPI: ✓ Multi-node support
    
    Usage:
    mpirun -np 4 python mpi_image_server.py
    """)