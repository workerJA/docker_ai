#!/bin/bash

# POPRAWNA konfiguracja - używamy DNS z routera
echo "🌐 POPRAWNA KONFIGURACJA SIECI"
echo "================================"
echo ""
echo "Router/DNS: 192.168.32.1"
echo "Ten komputer: 192.168.32.171"
echo "Nowa podsieć: 192.168.50.0/24"
echo ""

if [ "$EUID" -ne 0 ]; then 
    echo "Uruchom: sudo $0"
    exit 1
fi

# 1. Czyść starą konfigurację
echo "[1/5] Czyszczenie..."
ip addr flush dev enp2s0 2>/dev/null

# 2. Ustaw IP na enp2s0
echo "[2/5] Ustawianie IP 192.168.50.1 na enp2s0..."
ip addr add 192.168.50.1/24 dev enp2s0
ip link set enp2s0 up

# 3. Włącz forwarding
echo "[3/5] Włączanie IP forwarding..."
echo 1 > /proc/sys/net/ipv4/ip_forward

# 4. Konfiguracja NAT
echo "[4/5] Konfiguracja NAT..."
# Czyść stare
iptables -t nat -D POSTROUTING -o enp1s0 -j MASQUERADE 2>/dev/null
# Dodaj nowe
iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE
iptables -A FORWARD -i enp2s0 -o enp1s0 -j ACCEPT
iptables -A FORWARD -i enp1s0 -o enp2s0 -m state --state RELATED,ESTABLISHED -j ACCEPT

# 5. DNS forwarding przez iptables
echo "[5/5] Konfiguracja DNS forwarding..."
iptables -t nat -A PREROUTING -i enp2s0 -p udp --dport 53 -j DNAT --to 192.168.32.1
iptables -t nat -A PREROUTING -i enp2s0 -p tcp --dport 53 -j DNAT --to 192.168.32.1

echo ""
echo "✅ GOTOWE!"
echo ""
echo "📝 KONFIGURACJA DLA DRUGIEGO KOMPUTERA:"
echo "========================================"
echo "IP: 192.168.50.100"
echo "Maska: 255.255.255.0"
echo "Brama: 192.168.50.1"
echo "DNS: 192.168.32.1  ← DNS z twojego routera!"
echo ""
echo "Alternatywnie DNS:"
echo "  192.168.50.1  (ten komputer przekaże do routera)"
echo "  8.8.8.8       (Google DNS bezpośrednio)"
echo ""
echo "📊 Test połączenia:"
echo "1. Na drugim komputerze: ping 192.168.50.1"
echo "2. Na drugim komputerze: ping 192.168.32.1"
echo "3. Na drugim komputerze: ping google.com"
