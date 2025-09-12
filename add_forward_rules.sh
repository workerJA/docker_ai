#!/bin/bash

# Włącz IP forwarding
sudo sh -c 'echo 1 > /proc/sys/net/ipv4/ip_forward'

# Dodaj reguły MASQUERADE
sudo iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE
sudo iptables -t nat -A POSTROUTING -o wlxf4ec388beb8c -j MASQUERADE

# Dodaj reguły FORWARD - zezwól na ruch z enp2s0 na zewnątrz
sudo iptables -A FORWARD -i enp2s0 -o enp1s0 -j ACCEPT
sudo iptables -A FORWARD -i enp1s0 -o enp2s0 -j ACCEPT

# Alternatywnie dla WiFi
sudo iptables -A FORWARD -i enp2s0 -o wlxf4ec388beb8c -j ACCEPT
sudo iptables -A FORWARD -i wlxf4ec388beb8c -o enp2s0 -j ACCEPT

# Zezwól na połączenia ESTABLISHED i RELATED
sudo iptables -A FORWARD -m state --state RELATED,ESTABLISHED -j ACCEPT

echo "Reguły FORWARD:"
sudo iptables -L FORWARD -n -v

echo ""
echo "Reguły NAT:"
sudo iptables -t nat -L POSTROUTING -n -v

echo ""
echo "Gotowe! Pełne udostępnianie internetu przez enp2s0 powinno działać."