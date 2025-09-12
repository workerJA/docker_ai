#!/bin/bash

# Konfiguracja Network Bridge dla drugiego komputera
# Pozwala podłączyć drugi komputer kablem i dzielić internet

echo "🌐 KONFIGURACJA BRIDGE SIECIOWEGO"
echo "==================================="
echo ""
echo "Ten skrypt skonfiguruje bridge między:"
echo "  • enp1s0 (internet) "
echo "  • enp2s0 (dla drugiego komputera)"
echo ""

# Kolory
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Sprawdź uprawnienia
if [ "$EUID" -ne 0 ]; then 
    echo -e "${RED}❌ Uruchom jako root: sudo $0${NC}"
    exit 1
fi

echo "📋 KROK 1: Instalacja narzędzi bridge"
echo "--------------------------------------"
apt-get update
apt-get install -y bridge-utils net-tools

echo ""
echo "🔧 KROK 2: Tworzenie bridge br0"
echo "--------------------------------"

# Zatrzymaj NetworkManager na czas konfiguracji
systemctl stop NetworkManager 2>/dev/null || true

# Usuń stary bridge jeśli istnieje
ip link delete br0 2>/dev/null || true

# Utwórz nowy bridge
brctl addbr br0
echo -e "${GREEN}✅ Bridge br0 utworzony${NC}"

# Dodaj interfejsy do bridge
brctl addif br0 enp1s0
brctl addif br0 enp2s0
echo -e "${GREEN}✅ Interfejsy dodane do bridge${NC}"

# Włącz STP (Spanning Tree Protocol) dla bezpieczeństwa
brctl stp br0 on

# Ustaw interfejsy
ip link set dev enp1s0 up
ip link set dev enp2s0 up
ip link set dev br0 up

echo ""
echo "🌐 KROK 3: Konfiguracja IP"
echo "--------------------------"

# Opcja 1: DHCP (automatyczne)
echo "Próba uzyskania IP przez DHCP..."
dhclient br0 2>/dev/null || {
    # Opcja 2: Statyczne IP jeśli DHCP nie działa
    echo "Ustawianie statycznego IP..."
    ip addr add 192.168.32.171/24 dev br0
    ip route add default via 192.168.32.1
    echo "nameserver 8.8.8.8" > /etc/resolv.conf
    echo "nameserver 8.8.4.4" >> /etc/resolv.conf
}

echo ""
echo "🔥 KROK 4: Konfiguracja NAT i forwarding"
echo "----------------------------------------"

# Włącz IP forwarding
echo 1 > /proc/sys/net/ipv4/ip_forward
sysctl -w net.ipv4.ip_forward=1

# Konfiguracja iptables dla NAT
iptables -t nat -A POSTROUTING -o br0 -j MASQUERADE
iptables -A FORWARD -i br0 -j ACCEPT
iptables -A FORWARD -o br0 -j ACCEPT

echo -e "${GREEN}✅ NAT skonfigurowany${NC}"

echo ""
echo "📝 KROK 5: Tworzenie konfiguracji trwałej"
echo "------------------------------------------"

# Netplan config (dla Ubuntu 18.04+)
cat > /etc/netplan/99-bridge.yaml << 'EOF'
network:
  version: 2
  renderer: networkd
  ethernets:
    enp1s0:
      dhcp4: no
    enp2s0:
      dhcp4: no
  bridges:
    br0:
      interfaces: [enp1s0, enp2s0]
      dhcp4: yes
      optional: true
      parameters:
        stp: true
        forward-delay: 4
EOF

echo -e "${GREEN}✅ Konfiguracja zapisana do /etc/netplan/99-bridge.yaml${NC}"

# Alternatywna konfiguracja dla /etc/network/interfaces
cat > /tmp/bridge_interfaces << 'EOF'
# Bridge configuration
auto lo
iface lo inet loopback

auto enp1s0
iface enp1s0 inet manual

auto enp2s0
iface enp2s0 inet manual

auto br0
iface br0 inet dhcp
    bridge_ports enp1s0 enp2s0
    bridge_stp on
    bridge_fd 0
    bridge_maxwait 0
EOF

echo ""
echo "💻 KROK 6: Konfiguracja DHCP dla drugiego komputera"
echo "----------------------------------------------------"

# Prosty DHCP server dla drugiego komputera
cat > /tmp/dnsmasq_bridge.conf << 'EOF'
interface=br0
bind-interfaces
dhcp-range=192.168.100.50,192.168.100.150,12h
dhcp-option=3,192.168.32.1
dhcp-option=6,8.8.8.8,8.8.4.4
dhcp-authoritative
EOF

echo ""
echo "🔍 KROK 7: Sprawdzenie konfiguracji"
echo "------------------------------------"

echo "Status bridge:"
brctl show br0

echo ""
echo "Adresy IP:"
ip addr show br0 | grep inet

echo ""
echo "Routing:"
ip route | head -5

echo ""
echo "==============================================="
echo -e "${GREEN}✅ BRIDGE SKONFIGUROWANY!${NC}"
echo "==============================================="
echo ""
echo "📌 INSTRUKCJA DLA DRUGIEGO KOMPUTERA:"
echo "--------------------------------------"
echo "1. Podłącz kabel sieciowy do portu enp2s0"
echo "2. Na drugim komputerze ustaw:"
echo "   • DHCP: Automatycznie"
echo "   LUB"
echo "   • IP: 192.168.100.100"
echo "   • Maska: 255.255.255.0"
echo "   • Brama: 192.168.32.171"
echo "   • DNS: 8.8.8.8"
echo ""
echo "💡 KOMENDY POMOCNICZE:"
echo "----------------------"
echo "• Status bridge: brctl show"
echo "• Restart bridge: systemctl restart systemd-networkd"
echo "• Logi: journalctl -xe"
echo "• Test: ping -I br0 8.8.8.8"
echo ""
echo "🔄 Aby zastosować natychmiast:"
echo "   netplan apply  (Ubuntu 18.04+)"
echo "   LUB"
echo "   systemctl restart networking"
echo ""