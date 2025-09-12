#!/bin/bash

# Konfiguracja udostępniania internetu przez enp2s0
# Karta enp2s0 będzie działać jako router/gateway dla podłączonych urządzeń

echo "Konfiguracja udostępniania internetu przez enp2s0..."

# Ustaw adres IP na karcie enp2s0 (podsieć 192.168.100.0/24)
echo "1. Ustawianie adresu IP na enp2s0..."
sudo ip addr flush dev enp2s0
sudo ip addr add 192.168.100.1/24 dev enp2s0
sudo ip link set enp2s0 up

# Włącz forwarding IP
echo "2. Włączanie forwardingu IP..."
sudo sysctl -w net.ipv4.ip_forward=1
# Zapisz na stałe
echo "net.ipv4.ip_forward=1" | sudo tee /etc/sysctl.d/99-ip-forward.conf

# Skonfiguruj NAT/Masquerading
echo "3. Konfigurowanie NAT (masquerading)..."
# Usuń stare reguły NAT jeśli istnieją
sudo iptables -t nat -D POSTROUTING -o enp1s0 -j MASQUERADE 2>/dev/null
sudo iptables -t nat -D POSTROUTING -o wlxf4ec388beb8c -j MASQUERADE 2>/dev/null

# Dodaj NAT dla połączenia przez enp1s0 (ethernet z internetem)
sudo iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE
# Alternatywnie przez WiFi
sudo iptables -t nat -A POSTROUTING -o wlxf4ec388beb8c -j MASQUERADE

# Zezwól na forwarding między interfejsami
sudo iptables -A FORWARD -i enp2s0 -o enp1s0 -j ACCEPT
sudo iptables -A FORWARD -i enp1s0 -o enp2s0 -m state --state RELATED,ESTABLISHED -j ACCEPT
sudo iptables -A FORWARD -i enp2s0 -o wlxf4ec388beb8c -j ACCEPT
sudo iptables -A FORWARD -i wlxf4ec388beb8c -o enp2s0 -m state --state RELATED,ESTABLISHED -j ACCEPT

# Instalacja i konfiguracja DHCP serwera
echo "4. Sprawdzanie DHCP serwera..."
if ! command -v dnsmasq &> /dev/null; then
    echo "Instalowanie dnsmasq..."
    sudo apt-get update
    sudo apt-get install -y dnsmasq
fi

# Zatrzymaj dnsmasq na czas konfiguracji
sudo systemctl stop dnsmasq 2>/dev/null

# Konfiguracja dnsmasq dla enp2s0
echo "5. Konfigurowanie DHCP serwera..."
sudo tee /etc/dnsmasq.d/enp2s0.conf > /dev/null <<EOF
# Interfejs dla DHCP
interface=enp2s0
# Zakres DHCP
dhcp-range=192.168.100.50,192.168.100.200,255.255.255.0,12h
# Gateway
dhcp-option=3,192.168.100.1
# DNS (Google DNS)
dhcp-option=6,8.8.8.8,8.8.4.4
# Nie słuchaj na innych interfejsach
bind-interfaces
# Włącz serwer DNS
listen-address=192.168.100.1
EOF

# Restart dnsmasq
echo "6. Uruchamianie DHCP serwera..."
sudo systemctl restart dnsmasq
sudo systemctl enable dnsmasq

# Zapisz reguły iptables
echo "7. Zapisywanie konfiguracji firewall..."
sudo iptables-save | sudo tee /etc/iptables/rules.v4 > /dev/null

# Pokaż status
echo ""
echo "=== Konfiguracja zakończona ==="
echo ""
echo "Status interfejsu enp2s0:"
ip addr show enp2s0 | grep inet
echo ""
echo "Forwarding IP:"
cat /proc/sys/net/ipv4/ip_forward
echo ""
echo "Status DHCP serwera:"
sudo systemctl status dnsmasq --no-pager | head -10
echo ""
echo "Instrukcje dla klientów:"
echo "- Podłącz urządzenie do karty enp2s0"
echo "- Urządzenie otrzyma adres IP z zakresu 192.168.100.50-200"
echo "- Gateway: 192.168.100.1"
echo "- DNS: 8.8.8.8, 8.8.4.4"