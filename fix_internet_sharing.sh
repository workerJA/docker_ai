#!/bin/bash

echo "Naprawianie udostępniania internetu przez enp2s0..."

# Włącz IP forwarding
echo "1. Włączanie IP forwarding..."
sudo sysctl -w net.ipv4.ip_forward=1

# Sprawdź która karta ma internet
DEFAULT_IFACE=$(ip route | grep '^default' | head -1 | awk '{print $5}')
echo "2. Wykryto domyślny interfejs z internetem: $DEFAULT_IFACE"

# Dodaj reguły NAT masquerading
echo "3. Konfigurowanie NAT..."
sudo iptables -t nat -A POSTROUTING -s 10.42.0.0/24 -o $DEFAULT_IFACE -j MASQUERADE

# Dodaj reguły FORWARD
echo "4. Dodawanie reguł FORWARD..."
sudo iptables -A FORWARD -i enp2s0 -o $DEFAULT_IFACE -j ACCEPT
sudo iptables -A FORWARD -i $DEFAULT_IFACE -o enp2s0 -m state --state RELATED,ESTABLISHED -j ACCEPT

# Alternatywna metoda - usuń blokady firewall
echo "5. Upewnianie się, że firewall nie blokuje..."
sudo iptables -P FORWARD ACCEPT

# Restart połączenia
echo "6. Restart połączenia współdzielonego..."
sudo nmcli connection down "Shared-enp2s0" 2>/dev/null
sudo nmcli connection up "Shared-enp2s0"

# Pokaż status
echo ""
echo "=== Status ==="
echo "IP Forwarding: $(cat /proc/sys/net/ipv4/ip_forward)"
echo "Adres IP enp2s0:"
ip addr show enp2s0 | grep inet
echo ""
echo "Reguły NAT (sprawdź czy jest MASQUERADE):"
sudo iptables -t nat -L POSTROUTING -n | grep MASQUERADE
echo ""
echo "Test: Podłączone urządzenie powinno teraz mieć dostęp do internetu!"