#!/bin/bash

# Włącz IP forwarding
sudo sh -c 'echo 1 > /proc/sys/net/ipv4/ip_forward'

# Sprawdź status
echo "IP forwarding: $(cat /proc/sys/net/ipv4/ip_forward)"

# Dodaj podstawową regułę NAT jeśli jej nie ma
sudo iptables -t nat -C POSTROUTING -s 10.42.0.0/24 -j MASQUERADE 2>/dev/null || \
sudo iptables -t nat -A POSTROUTING -s 10.42.0.0/24 -j MASQUERADE

echo "NAT skonfigurowany dla sieci 10.42.0.0/24"