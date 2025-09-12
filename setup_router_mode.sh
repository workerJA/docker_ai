#!/bin/bash

# Konfiguracja komputera jako routera z DHCP i DNS
# Działasz jako router przekazując internet drugiemu komputerowi

echo "🌐 KONFIGURACJA TRYBU ROUTER"
echo "============================="
echo ""
echo "Ten komputer będzie działał jako router"
echo "przekazując internet z enp1s0 do enp2s0"
echo ""

# Sprawdź czy uruchomiono jako root
if [ "$EUID" -ne 0 ]; then 
    echo "❌ Uruchom jako root: sudo $0"
    exit 1
fi

# 1. Konfiguracja interfejsu enp2s0 z własną podsiecią
echo "📡 Krok 1: Konfiguracja interfejsu enp2s0"
ip addr flush dev enp2s0
ip addr add 10.0.0.1/24 dev enp2s0
ip link set enp2s0 up
echo "✅ enp2s0: 10.0.0.1/24"

# 2. Włącz IP forwarding (routing)
echo ""
echo "🔀 Krok 2: Włączanie routingu"
echo 1 > /proc/sys/net/ipv4/ip_forward
sysctl -w net.ipv4.ip_forward=1

# Zapisz na stałe
if ! grep -q "net.ipv4.ip_forward=1" /etc/sysctl.conf; then
    echo "net.ipv4.ip_forward=1" >> /etc/sysctl.conf
fi
echo "✅ Routing włączony"

# 3. Konfiguracja NAT (Network Address Translation)
echo ""
echo "🔄 Krok 3: Konfiguracja NAT"

# Wyczyść stare reguły
iptables -t nat -F
iptables -F FORWARD

# Ustaw nowe reguły NAT
iptables -t nat -A POSTROUTING -o enp1s0 -j MASQUERADE
iptables -A FORWARD -i enp2s0 -o enp1s0 -j ACCEPT
iptables -A FORWARD -i enp1s0 -o enp2s0 -m state --state RELATED,ESTABLISHED -j ACCEPT

# Zezwól na ruch DHCP
iptables -A INPUT -i enp2s0 -p udp --dport 67:68 -j ACCEPT
iptables -A INPUT -i enp2s0 -p udp --dport 53 -j ACCEPT

echo "✅ NAT skonfigurowany"

# 4. Instalacja i konfiguracja dnsmasq (DHCP + DNS)
echo ""
echo "🏠 Krok 4: Konfiguracja DHCP i DNS (dnsmasq)"

# Instaluj dnsmasq jeśli nie ma
if ! command -v dnsmasq &> /dev/null; then
    apt-get update
    apt-get install -y dnsmasq
fi

# Zatrzymaj dnsmasq na czas konfiguracji
systemctl stop dnsmasq 2>/dev/null

# Backup oryginalnej konfiguracji
cp /etc/dnsmasq.conf /etc/dnsmasq.conf.backup 2>/dev/null

# Nowa konfiguracja dnsmasq
cat > /etc/dnsmasq.conf << 'EOF'
# Interfejs do nasłuchiwania
interface=enp2s0
bind-interfaces

# Zakres DHCP
dhcp-range=10.0.0.100,10.0.0.200,12h

# Brama domyślna
dhcp-option=3,10.0.0.1

# DNS (Google)
dhcp-option=6,8.8.8.8,8.8.4.4

# Nazwa domeny
domain=local

# Cache DNS
cache-size=1000

# Nie czytaj /etc/resolv.conf
no-resolv

# Upstream DNS
server=8.8.8.8
server=8.8.4.4
server=1.1.1.1

# Logowanie
log-queries
log-dhcp
EOF

echo "✅ dnsmasq skonfigurowany"

# 5. Uruchom dnsmasq
echo ""
echo "▶️ Krok 5: Uruchamianie usług"
systemctl start dnsmasq
systemctl enable dnsmasq

if systemctl is-active --quiet dnsmasq; then
    echo "✅ dnsmasq działa"
else
    echo "⚠️ Problem z dnsmasq - sprawdź logi: journalctl -xe"
fi

# 6. Zapisz reguły iptables
echo ""
echo "💾 Krok 6: Zapisywanie konfiguracji"

# Instaluj iptables-persistent
if ! dpkg -l | grep -q iptables-persistent; then
    DEBIAN_FRONTEND=noninteractive apt-get install -y iptables-persistent
fi

# Zapisz reguły
iptables-save > /etc/iptables/rules.v4
echo "✅ Reguły iptables zapisane"

# 7. Status
echo ""
echo "📊 PODSUMOWANIE KONFIGURACJI"
echo "============================="
echo ""
echo "🖥️ Ten komputer (Router):"
echo "  • enp1s0: $(ip -4 addr show enp1s0 | grep inet | awk '{print $2}')"
echo "  • enp2s0: 10.0.0.1/24 (LAN dla drugiego komputera)"
echo ""
echo "💻 Drugi komputer otrzyma:"
echo "  • IP: 10.0.0.100-200 (automatycznie przez DHCP)"
echo "  • Brama: 10.0.0.1"
echo "  • DNS: 8.8.8.8, 8.8.4.4"
echo ""
echo "📝 Lub ustaw ręcznie na drugim komputerze:"
echo "  • IP: 10.0.0.100"
echo "  • Maska: 255.255.255.0"
echo "  • Brama: 10.0.0.1"
echo "  • DNS: 10.0.0.1 (lub 8.8.8.8)"
echo ""
echo "🔍 Komendy diagnostyczne:"
echo "  • Status DHCP: systemctl status dnsmasq"
echo "  • Logi DHCP: journalctl -u dnsmasq -f"
echo "  • Przydzielone IP: cat /var/lib/misc/dnsmasq.leases"
echo "  • Test routingu: ping -I enp2s0 8.8.8.8"
echo "  • Reguły NAT: iptables -t nat -L -v"
echo ""
echo "✅ ROUTER SKONFIGUROWANY!"
echo "Podłącz drugi komputer kablem do portu enp2s0"
echo ""