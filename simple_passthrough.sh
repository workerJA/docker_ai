#!/bin/bash

# Prosta konfiguracja - tylko przepuść internet
# Bez certyfikatów, bez komplikacji

echo "🌐 PROSTA KONFIGURACJA PASS-THROUGH"
echo "===================================="
echo ""

# Sprawdź sudo
if [ "$EUID" -ne 0 ]; then 
    echo "❌ Uruchom: sudo $0"
    exit 1
fi

echo "📡 Konfiguracja interfejsów..."

# 1. Nadaj IP dla enp2s0
ip addr add 10.0.0.1/24 dev enp2s0 2>/dev/null || echo "IP już ustawione"
ip link set enp2s0 up

# 2. Włącz forwarding
echo 1 > /proc/sys/net/ipv4/ip_forward

# 3. Prosty NAT - przepuść wszystko
iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE
iptables -A FORWARD -i enp2s0 -j ACCEPT
iptables -A FORWARD -o enp2s0 -j ACCEPT

# 4. Wyłącz filtrowanie
iptables -P FORWARD ACCEPT
iptables -P INPUT ACCEPT
iptables -P OUTPUT ACCEPT

echo ""
echo "✅ GOTOWE!"
echo ""
echo "Na drugim komputerze ustaw:"
echo "============================="
echo "IP: 10.0.0.100"
echo "Maska: 255.255.255.0"
echo "Brama: 10.0.0.1"
echo "DNS: 8.8.8.8"
echo ""
echo "To wszystko! Internet powinien działać."