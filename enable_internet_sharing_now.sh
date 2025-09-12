#!/bin/bash

echo "Włączanie udostępniania internetu..."
echo "=================================="

# 1. Włącz IP forwarding
echo "1. Włączanie IP forwarding..."
sudo sh -c 'echo 1 > /proc/sys/net/ipv4/ip_forward'

# 2. Dodaj regułę NAT MASQUERADE
echo "2. Dodawanie NAT MASQUERADE..."
sudo iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE

# 3. Dodaj reguły FORWARD
echo "3. Dodawanie reguł FORWARD..."
sudo iptables -A FORWARD -i enp2s0 -o enp1s0 -j ACCEPT
sudo iptables -A FORWARD -i enp1s0 -o enp2s0 -m state --state RELATED,ESTABLISHED -j ACCEPT

# 4. Zapisz na stałe
echo "4. Zapisywanie konfiguracji na stałe..."
sudo sh -c 'echo "net.ipv4.ip_forward=1" > /etc/sysctl.d/99-ip-forward.conf'

echo ""
echo "GOTOWE! Sprawdzanie statusu:"
echo "============================="
echo "IP Forwarding: $(cat /proc/sys/net/ipv4/ip_forward) (1 = włączony)"
echo ""
echo "Reguły NAT:"
sudo iptables -t nat -L POSTROUTING -n | grep MASQUERADE
echo ""
echo "Reguły FORWARD:"
sudo iptables -L FORWARD -n | grep -E "enp2s0|enp1s0"
echo ""
echo "Udostępnianie internetu przez enp2s0 jest aktywne!"