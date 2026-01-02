#!/usr/bin/env python3
"""
Swiss Army Knife Automation Suite
A comprehensive tool leveraging all installed packages
"""

import os
import sys
from modules import web_automation, network_scanner, qr_tools, voice_control, gui_automation, image_tools

def main():
    print("🔧 Swiss Army Knife Automation Suite")
    print("=" * 50)
    
    while True:
        print("\n📋 Available Modules:")
        print("1. 🌐 Web Automation & Scraping")
        print("2. 🔍 Network Scanner")
        print("3. 📱 QR Code Tools")
        print("4. 🎤 Voice Control")
        print("5. 🖥️ GUI Automation")
        print("6. 🖼️ Image Tools")
        print("7. 🌐 Web Dashboard")
        print("8. 🚪 Exit")
        
        choice = input("\nChoose module (1-8): ").strip()
        
        if choice == "1":
            web_automation.menu()
        elif choice == "2":
            network_scanner.menu()
        elif choice == "3":
            qr_tools.menu()
        elif choice == "4":
            voice_control.menu()
        elif choice == "5":
            gui_automation.menu()
        elif choice == "6":
            image_tools.menu()
        elif choice == "7":
            start_web_dashboard()
        elif choice == "8":
            print("👋 Goodbye!")
            break
        else:
            print("❌ Invalid choice!")

def start_web_dashboard():
    print("🚀 Starting Web Dashboard...")
    os.system("cd web_dashboard && python app.py")

if __name__ == "__main__":
    main()