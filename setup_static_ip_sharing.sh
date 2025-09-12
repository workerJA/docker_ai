#!/bin/bash

echo "Konfiguracja stałego IP dla udostępniania internetu"
echo "===================================================="

# 1. Usuń istniejące połączenie
echo "1. Usuwanie starego połączenia..."
sudo nmcli connection delete "Shared-enp2s0" 2>/dev/null

# 2. Utwórz nowe połączenie ze stałym IP
echo "2. Tworzenie połączenia ze stałym adresem IP..."
sudo nmcli connection add \
    type ethernet \
    con-name "Static-Share-enp2s0" \
    ifname enp2s0 \
    ipv4.method manual \
    ipv4.addresses 192.168.100.1/24 \
    ipv4.gateway 192.168.100.1 \
    ipv6.method ignore

# 3. Konfiguracja DHCP serwera przez dnsmasq
echo "3. Konfiguracja DHCP serwera..."
sudo tee /etc/dnsmasq.d/enp2s0-static.conf > /dev/null <<EOF
interface=enp2s0
dhcp-range=192.168.100.10,192.168.100.250,255.255.255.0,12h
dhcp-option=3,192.168.100.1
dhcp-option=6,8.8.8.8,8.8.4.4
bind-interfaces
listen-address=192.168.100.1
EOF

# 4. Restart dnsmasq
echo "4. Restart DHCP serwera..."
sudo systemctl restart dnsmasq

# 5. Aktywuj połączenie
echo "5. Aktywacja połączenia..."
sudo nmcli connection up "Static-Share-enp2s0"

# 6. Włącz forwarding i NAT
echo "6. Konfiguracja forwardingu i NAT..."
sudo sh -c 'echo 1 > /proc/sys/net/ipv4/ip_forward'
sudo iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE
sudo iptables -t nat -A POSTROUTING -o wlxf4ec388beb8c -j MASQUERADE
sudo iptables -A FORWARD -i enp2s0 -o enp1s0 -j ACCEPT
sudo iptables -A FORWARD -i enp1s0 -o enp2s0 -m state --state RELATED,ESTABLISHED -j ACCEPT
sudo iptables -A FORWARD -i enp2s0 -o wlxf4ec388beb8c -j ACCEPT
sudo iptables -A FORWARD -i wlxf4ec388beb8c -o enp2s0 -m state --state RELATED,ESTABLISHED -j ACCEPT

echo ""
echo "GOTOWE! Konfiguracja stałego IP:"
echo "================================"
echo "IP karty enp2s0: 192.168.100.1"
echo "Zakres DHCP: 192.168.100.10-250"
echo "Gateway: 192.168.100.1"
echo "DNS: 8.8.8.8, 8.8.4.4"
echo ""
ip addr show enp2s0 | grep inet