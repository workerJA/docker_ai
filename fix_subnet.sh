#!/bin/bash

# Naprawiona konfiguracja z inną podsiecią
echo "🔧 NAPRAWA PODSIECI"
echo "=================="
echo ""
echo "Router ma: 192.168.32.0/24"
echo "My użyjemy: 192.168.50.0/24"
echo ""

if [ "$EUID" -ne 0 ]; then 
    echo "Uruchom: sudo $0"
    exit 1
fi

# Wyczyść stare IP z enp2s0
echo "Czyszczenie starej konfiguracji..."
ip addr flush dev enp2s0

# Ustaw nową podsieć 192.168.50.0/24
echo "Ustawianie nowej podsieci..."
ip addr add 192.168.50.1/24 dev enp2s0
ip link set enp2s0 up

# Włącz forwarding
echo "Włączanie routingu..."
echo 1 > /proc/sys/net/ipv4/ip_forward
sysctl -w net.ipv4.ip_forward=1 > /dev/null

# Wyczyść stare reguły NAT
echo "Czyszczenie starych reguł NAT..."
iptables -t nat -F
iptables -F FORWARD

# Ustaw NAT dla nowej podsieci
echo "Konfiguracja NAT..."
iptables -t nat -A POSTROUTING -s 192.168.50.0/24 -o enp1s0 -j MASQUERADE
iptables -A FORWARD -s 192.168.50.0/24 -o enp1s0 -j ACCEPT
iptables -A FORWARD -d 192.168.50.0/24 -m state --state ESTABLISHED,RELATED -j ACCEPT
iptables -A FORWARD -i enp2s0 -o enp1s0 -j ACCEPT
iptables -A FORWARD -i enp1s0 -o enp2s0 -j ACCEPT

# Polityka ACCEPT
iptables -P FORWARD ACCEPT

# Status
echo ""
echo "✅ SKONFIGUROWANE!"
echo ""
echo "Ten komputer:"
echo "  enp1s0: $(ip -4 addr show enp1s0 | grep inet | awk '{print $2}')"
echo "  enp2s0: 192.168.50.1/24"
echo ""
echo "💻 KONFIGURACJA DLA DRUGIEGO KOMPUTERA:"
echo "========================================"
echo "IP: 192.168.50.100"
echo "Maska: 255.255.255.0"
echo "Brama: 192.168.50.1"
echo "DNS: 8.8.8.8"
echo "       8.8.4.4"
echo ""
echo "Test z tego komputera:"
echo "  ping 192.168.50.100  (po ustawieniu IP na drugim)"
echo ""
echo "Test z drugiego komputera:"
echo "  ping 192.168.50.1    (sprawdza bramę)"
echo "  ping 8.8.8.8         (sprawdza internet)"