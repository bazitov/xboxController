#!/bin/bash
#
# Xbox Controller Remapper - System Setup Script
# Run this script on Raspberry Pi to install dependencies and configure the system.
#
# This version uses pyatv for network-based Apple TV control.
#

set -e

echo "================================================"
echo "Xbox Controller Remapper - System Setup"
echo "(Network Control via pyatv)"
echo "================================================"
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "Please run as root: sudo ./setup.sh"
    exit 1
fi

# Get the actual user (not root)
ACTUAL_USER=${SUDO_USER:-$USER}
ACTUAL_HOME=$(getent passwd "$ACTUAL_USER" | cut -d: -f6)
echo "Setting up for user: $ACTUAL_USER"
echo ""

# Step 1: Update system
echo "[1/6] Updating system packages..."
apt-get update
apt-get upgrade -y

# Step 2: Install system dependencies
echo ""
echo "[2/6] Installing system dependencies..."
apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    python3-full \
    python3-evdev \
    git

# Step 3: Create virtual environment and install Python packages
echo ""
echo "[3/6] Creating Python virtual environment..."
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Create venv as the actual user (not root)
sudo -u "$ACTUAL_USER" python3 -m venv --system-site-packages venv

# Install packages in venv
echo "Installing Python packages in virtual environment..."
sudo -u "$ACTUAL_USER" ./venv/bin/pip install pyatv evdev

# Step 4: Add user to input group
echo ""
echo "[4/6] Adding user to input group..."
usermod -aG input "$ACTUAL_USER"

# Step 5: Create udev rules for Xbox controller
echo ""
echo "[5/6] Creating udev rules..."

cat > /etc/udev/rules.d/99-xbox-controller.rules << 'EOF'
# Xbox Controller - allow access for input group
SUBSYSTEM=="input", ATTRS{idVendor}=="045e", MODE="0666", GROUP="input"

# Xbox Wireless Controller
SUBSYSTEM=="input", ATTRS{idVendor}=="045e", ATTRS{idProduct}=="02fd", MODE="0666", GROUP="input"

# Xbox One Controller (USB)
SUBSYSTEM=="input", ATTRS{idVendor}=="045e", ATTRS{idProduct}=="02ea", MODE="0666", GROUP="input"

# Xbox One Controller (Bluetooth)
SUBSYSTEM=="input", ATTRS{idVendor}=="045e", ATTRS{idProduct}=="02e0", MODE="0666", GROUP="input"

# Xbox Series X|S Controller (USB)
SUBSYSTEM=="input", ATTRS{idVendor}=="045e", ATTRS{idProduct}=="0b12", MODE="0666", GROUP="input"

# Xbox Series X|S Controller (Bluetooth)
SUBSYSTEM=="input", ATTRS{idVendor}=="045e", ATTRS{idProduct}=="0b13", MODE="0666", GROUP="input"
EOF

# Reload udev rules
udevadm control --reload-rules
udevadm trigger

# Step 6: Install systemd service
echo ""
echo "[6/6] Installing systemd service..."

# Copy service file
cp "$SCRIPT_DIR/xbox-remap.service" /etc/systemd/system/

# Update the service file with correct paths and user
sed -i "s|/home/pi/xbox-remap|$SCRIPT_DIR|g" /etc/systemd/system/xbox-remap.service
sed -i "s|User=pi|User=$ACTUAL_USER|g" /etc/systemd/system/xbox-remap.service
sed -i "s|Group=pi|Group=$ACTUAL_USER|g" /etc/systemd/system/xbox-remap.service

# Reload systemd
systemctl daemon-reload

# Set ownership of project directory
chown -R "$ACTUAL_USER:$ACTUAL_USER" "$SCRIPT_DIR"

echo ""
echo "================================================"
echo "Setup complete!"
echo "================================================"
echo ""
echo "IMPORTANT: Before running the remapper, you must pair with Apple TV:"
echo ""
echo "  1. Make sure your Pi and Apple TV are on the same WiFi network"
echo ""
echo "  2. Run the pairing wizard:"
echo "     cd $SCRIPT_DIR"
echo "     ./venv/bin/atvremote wizard"
echo ""
echo "  3. Follow the prompts:"
echo "     - Select your Apple TV from the list"
echo "     - Enter the PIN shown on your TV screen"
echo "     - Credentials are saved automatically"
echo ""
echo "  4. Test the connection:"
echo "     ./venv/bin/atvremote playing"
echo ""
echo "Next steps after pairing:"
echo "  1. Connect Xbox controller via USB"
echo "  2. Run the remapper: $SCRIPT_DIR/venv/bin/python $SCRIPT_DIR/main.py"
echo ""
echo "To enable auto-start on boot:"
echo "  sudo systemctl enable xbox-remap"
echo "  sudo systemctl start xbox-remap"
echo ""
echo "To check service status:"
echo "  sudo systemctl status xbox-remap"
echo "  journalctl -u xbox-remap -f"
echo ""
echo "You may need to log out and back in for group changes to take effect."
echo ""
