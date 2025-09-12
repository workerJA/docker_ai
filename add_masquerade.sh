#!/bin/bash

# Włącz IP forwarding
sudo sh -c 'echo 1 > /proc/sys/net/ipv4/ip_forward'

# Dodaj MASQUERADE dla różnych interfejsów wyjściowych
# Dla enp1s0 (ethernet z internetem)
sudo iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE

# Dla WiFi (jeśli używasz WiFi jako źródła internetu)
sudo iptables -t nat -A POSTROUTING -o wlxf4ec388beb8c -j MASQUERADE

# Pokaż reguły NAT
echo "Reguły NAT POSTROUTING:"
sudo iptables -t nat -L POSTROUTING -n -v

echo ""
echo "IP forwarding: $(cat /proc/sys/net/ipv4/ip_forward)"
echo ""
echo "Gotowe! Urządzenia podłączone do enp2s0 powinny mieć teraz internet."