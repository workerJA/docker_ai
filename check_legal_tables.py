#!/usr/bin/env python3
import psycopg2
from psycopg2.extras import RealDictCursor

DATABASE_URL = 'postgresql://neondb_owner:npg_Uy9Kwf7juJsi@ep-super-band-ada7zgr3-pooler.c-2.us-east-1.aws.neon.tech/neondb?sslmode=require'

conn = psycopg2.connect(DATABASE_URL)
cur = conn.cursor(cursor_factory=RealDictCursor)

# Check master_legal_documents structure
cur.execute("""
    SELECT column_name, data_type 
    FROM information_schema.columns 
    WHERE table_name = 'master_legal_documents'
    ORDER BY ordinal_position
    LIMIT 20
""")

print("📚 master_legal_documents columns:")
for col in cur.fetchall():
    print(f"  {col['column_name']}: {col['data_type']}")

# Check if ai_analyzed column exists
cur.execute("""
    SELECT COUNT(*) as total,
           COUNT(CASE WHEN tresc_strony IS NOT NULL THEN 1 END) as with_content
    FROM master_legal_documents
""")
stats = cur.fetchone()
print(f"\n📊 Stats: {stats['total']} total, {stats['with_content']} with content")

# Sample document
cur.execute("""
    SELECT sygnatura_sprawy, substring(tresc_strony, 1, 200) as preview
    FROM master_legal_documents
    WHERE tresc_strony IS NOT NULL
    LIMIT 1
""")
sample = cur.fetchone()
if sample:
    print(f"\n📝 Sample: {sample['sygnatura_sprawy']}")
    print(f"Preview: {sample['preview']}...")

# Check v2 table
print("\n📚 master_legal_documents_v2:")
cur.execute("""
    SELECT COUNT(*) as total
    FROM master_legal_documents_v2
""")
v2_stats = cur.fetchone()
print(f"Total records: {v2_stats['total']}")

# Check vector table
print("\n🔍 master_legal_documents_vector:")
cur.execute("""
    SELECT COUNT(*) as total
    FROM master_legal_documents_vector
""")
vector_stats = cur.fetchone()
print(f"Total vectors: {vector_stats['total']}")

conn.close()
