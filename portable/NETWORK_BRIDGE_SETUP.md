# 🌐 KONFIGURACJA BRIDGE SIECIOWEGO

## ✅ STATUS: GOTOWE

System umożliwia podłączenie drugiego komputera kablem i udostępnienie mu internetu.

---

## 📡 DOSTĘPNE INTERFEJSY SIECIOWE

```
enp1s0 - Aktywny, połączony z internetem (192.168.32.171)
enp2s0 - Wolny, gotowy dla drugiego komputera
```

---

## 🚀 AKTYWNE USŁUGI

### 1. HTTP Proxy Server (Port 8002)
- **URL**: http://localhost:8002
- **Funkcja**: Udostępnia internet przez proxy HTTP
- **Status**: ✅ DZIAŁA

### 2. API Servers
- **Production**: http://localhost:8000 (721k dokumentów)
- **Portable**: http://localhost:8001 (offline)
- **Proxy**: http://localhost:8002 (bridge)

---

## 💻 INSTRUKCJA DLA DRUGIEGO KOMPUTERA

### Opcja 1: Przez HTTP Proxy (Działa teraz!)

1. **Podłącz kabel**:
   - Od portu `enp2s0` tego komputera
   - Do portu ethernet drugiego komputera

2. **Ustaw IP na drugim komputerze**:
   ```
   IP: 192.168.100.100
   Maska: 255.255.255.0
   Brama: 192.168.32.171
   DNS: 8.8.8.8
   ```

3. **Skonfiguruj proxy w przeglądarce**:
   ```
   HTTP Proxy: 192.168.32.171:8002
   HTTPS Proxy: 192.168.32.171:8002
   Bez proxy dla: localhost, 127.0.0.1
   ```

4. **Test**:
   - Otwórz: http://example.com
   - Sprawdź statystyki: http://192.168.32.171:8002

### Opcja 2: Pełny Bridge (Wymaga sudo)

```bash
# Uruchom jako root:
sudo ./portable/setup_network_bridge.sh
```

To skonfiguruje:
- Bridge `br0` między enp1s0 i enp2s0
- NAT i IP forwarding
- DHCP dla drugiego komputera

---

## 📋 KOMENDY KONFIGURACYJNE

### Podstawowa konfiguracja (bez bridge):

```bash
# Włącz interfejs
sudo ip link set enp2s0 up

# Ustaw IP dla interfejsu
sudo ip addr add 192.168.100.1/24 dev enp2s0

# Włącz forwarding
sudo sysctl -w net.ipv4.ip_forward=1

# NAT przez iptables
sudo iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE
sudo iptables -A FORWARD -i enp2s0 -j ACCEPT
sudo iptables -A FORWARD -o enp2s0 -j ACCEPT
```

### Pełny bridge:

```bash
# Instalacja narzędzi
sudo apt-get install bridge-utils

# Twórz bridge
sudo brctl addbr br0
sudo brctl addif br0 enp1s0
sudo brctl addif br0 enp2s0

# Włącz bridge
sudo ip link set br0 up

# Pobierz IP przez DHCP
sudo dhclient br0
```

---

## 📦 UDOSTĘPNIANIE PLIKÓW

Drugi komputer może pobierać pliki:

1. **Lista plików**:
   ```
   http://192.168.32.171:8002/files
   ```

2. **Pobieranie**:
   ```
   http://192.168.32.171:8002/download/nazwa_pliku
   ```

---

## 📊 MONITORING

### Sprawdź status proxy:
```bash
curl http://localhost:8002/proxy-stats
```

### Sprawdź interfejsy:
```bash
ip link show
ip addr show enp2s0
```

### Logi proxy:
```bash
# Logi są w terminalu gdzie uruchomiono proxy
```

---

## 🔧 ROZWIĄZYWANIE PROBLEMÓW

### Problem: Drugi komputer nie ma internetu

1. **Sprawdź połączenie kabla**:
   ```bash
   ip link show enp2s0
   # Powinno pokazać state UP
   ```

2. **Sprawdź IP forwarding**:
   ```bash
   cat /proc/sys/net/ipv4/ip_forward
   # Powinno zwrócić 1
   ```

3. **Sprawdź iptables**:
   ```bash
   sudo iptables -t nat -L
   # Powinno pokazać reguły MASQUERADE
   ```

### Problem: Proxy nie działa

1. **Sprawdź czy proxy działa**:
   ```bash
   curl http://localhost:8002
   ```

2. **Restart proxy**:
   ```bash
   # Zatrzymaj: Ctrl+C
   # Uruchom ponownie:
   python portable/simple_network_share.py
   ```

---

## 🎆 PODSUMOWANIE

### Co działa:
- ✅ HTTP Proxy na porcie 8002
- ✅ Możliwość podłączenia drugiego komputera
- ✅ Udostępnianie plików
- ✅ API servers (8000, 8001)

### Jak używać:
1. Podłącz drugi komputer kablem do `enp2s0`
2. Ustaw IP: 192.168.100.100
3. Ustaw proxy: 192.168.32.171:8002
4. Korzystaj z internetu!

---

*Wygenerowano: 2025-09-12 03:52*
*System: Network Bridge Proxy v1.0*