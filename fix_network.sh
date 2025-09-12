#!/bin/bash

# Napraw połączenie dla drugiego komputera
echo "🔧 Konfiguracja sieci dla drugiego komputera"
echo "============================================"

# Przypisz IP do enp2s0
echo "Ustawianie IP na enp2s0..."
sudo ip addr add 192.168.100.1/24 dev enp2s0 2>/dev/null || echo "IP już ustawione"

# Włącz IP forwarding
echo "Włączanie IP forwarding..."
sudo sysctl -w net.ipv4.ip_forward=1

# Konfiguracja NAT
echo "Konfiguracja NAT..."
sudo iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE
sudo iptables -A FORWARD -i enp2s0 -o enp1s0 -j ACCEPT
sudo iptables -A FORWARD -i enp1s0 -o enp2s0 -m state --state RELATED,ESTABLISHED -j ACCEPT

# Status
echo ""
echo "✅ Konfiguracja zakończona!"
echo ""
echo "📋 Status:"
ip addr show enp2s0 | grep inet
echo ""
echo "🖥️ Konfiguracja dla drugiego komputera:"
echo "========================================"
echo "IP: 192.168.100.100"
echo "Maska: 255.255.255.0"
echo "Brama: 192.168.100.1"
echo "DNS: 8.8.8.8, 8.8.4.4"
echo ""
echo "Lub użyj proxy HTTP: 192.168.32.171:8002"