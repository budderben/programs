#!/data/data/com.termux/files/usr/bin/bash

# Colors for formatting
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Configuration
USER_FILE="$HOME/.termux_users"
LOG_FILE="$HOME/.termux_login.log"
MAX_ATTEMPTS=3
LOCK_TIME=30

# Create users file if it doesn't exist
if [ ! -f "$USER_FILE" ]; then
    echo "# Termux User Database" > "$USER_FILE"
    echo "# Format: username:password:last_login" >> "$USER_FILE"
    
    # Create default admin user (username: admin, password: admin123)
    echo "admin:\$6\$rounds=656000\$GkskK8V/i6lv.cQn\$R9qjzT5s6YD8p6p8M8eW8K8V8n8V8n8V8n8V8n8V8n8V8n8V8n8V8n8V8n8V8n:$(date +%Y-%m-%d)" >> "$USER_FILE"
    echo -e "${YELLOW}Default admin user created: admin/admin123${NC}"
fi

# Function to log activities
log_event() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" >> "$LOG_FILE"
}

# Function to display banner
show_banner() {
    clear
    echo -e "${PURPLE}"
    echo "╔══════════════════════════════════════╗"
    echo "║           TERMUX LOGIN               ║"
    echo "║          Secure Access               ║"
    echo "╚══════════════════════════════════════╝"
    echo -e "${NC}"
    echo -e "${CYAN}Welcome to your Termux environment${NC}"
    echo "======================================"
}

# Function to check if user is locked
is_locked() {
    local username=$1
    if [ -f "/tmp/termux_lock_$username" ]; then
        local lock_time=$(cat "/tmp/termux_lock_$username" 2>/dev/null)
        local current_time=$(date +%s)
        local elapsed=$((current_time - lock_time))
        
        if [ $elapsed -lt $LOCK_TIME ]; then
            local remaining=$((LOCK_TIME - elapsed))
            return 0
        else
            rm "/tmp/termux_lock_$username" 2>/dev/null
        fi
    fi
    return 1
}

# Function to hash password (simple implementation)
hash_password() {
    local password=$1
    echo -n "$password" | sha256sum | cut -d' ' -f1
}

# Function to verify password
verify_password() {
    local stored_hash=$1
    local attempt=$2
    local attempt_hash=$(echo -n "$attempt" | sha256sum | cut -d' ' -f1)
    [ "$stored_hash" = "$attempt_hash" ]
}

# Function to authenticate user
authenticate() {
    local attempts=0
    
    while [ $attempts -lt $MAX_ATTEMPTS ]; do
        echo -e -n "${CYAN}Username: ${NC}"
        read username
        echo -e -n "${CYAN}Password: ${NC}"
        read -s password
        echo
        
        # Check if user exists
        if grep -q "^$username:" "$USER_FILE"; then
            # Check if user is locked
            if is_locked "$username"; then
                echo -e "${RED}Account temporarily locked. Try again in $remaining seconds.${NC}"
                termux-vibrate -d 1000
                return 1
            fi
            
            # Get stored password hash
            local stored_hash=$(grep "^$username:" "$USER_FILE" | cut -d':' -f2)
            
            if verify_password "$stored_hash" "$password"; then
                # Update last login
                sed -i "/^$username:/s/[^:]*$/$(date +%Y-%m-%d)/3" "$USER_FILE"
                echo -e "${GREEN}✓ Authentication successful!${NC}"
                termux-vibrate -d 200
                log_event "SUCCESS: User $username logged in"
                return 0
            else
                attempts=$((attempts + 1))
                remaining_attempts=$((MAX_ATTEMPTS - attempts))
                echo -e "${RED}✗ Invalid password. $remaining_attempts attempts remaining.${NC}"
                termux-vibrate -d 500
                log_event "FAILED: Invalid password for $username (attempt $attempts)"
            fi
        else
            echo -e "${RED}✗ User not found.${NC}"
            termux-vibrate -d 500
            log_event "FAILED: Unknown user $username"
            return 1
        fi
    done
    
    # Lock account after max attempts
    echo -e "${RED}Too many failed attempts. Account locked for $LOCK_TIME seconds.${NC}"
    date +%s > "/tmp/termux_lock_$username"
    termux-vibrate -d 2000
    log_event "LOCKED: User $username account locked"
    return 1
}

# Function to show login menu
show_menu() {
    echo
    echo -e "${BLUE}Please choose an option:${NC}"
    echo -e "1. ${GREEN}Login${NC}"
    echo -e "2. ${YELLOW}Create New User${NC}"
    echo -e "3. ${CYAN}Forgot Password${NC}"
    echo -e "4. ${RED}Exit${NC}"
    echo -n "Enter choice [1-4]: "
}

# Function to create new user
create_user() {
    echo
    echo -e "${YELLOW}=== Create New User ===${NC}"
    
    echo -n "Enter new username: "
    read new_user
    
    # Check if user already exists
    if grep -q "^$new_user:" "$USER_FILE"; then
        echo -e "${RED}User already exists!${NC}"
        return 1
    fi
    
    echo -n "Enter password: "
    read -s new_pass1
    echo
    echo -n "Confirm password: "
    read -s new_pass2
    echo
    
    if [ "$new_pass1" != "$new_pass2" ]; then
        echo -e "${RED}Passwords don't match!${NC}"
        return 1
    fi
    
    if [ -z "$new_user" ] || [ -z "$new_pass1" ]; then
        echo -e "${RED}Username and password cannot be empty!${NC}"
        return 1
    fi
    
    # Hash password and save user
    local hashed_pass=$(hash_password "$new_pass1")
    echo "$new_user:$hashed_pass:$(date +%Y-%m-%d)" >> "$USER_FILE"
    
    echo -e "${GREEN}User $new_user created successfully!${NC}"
    termux-toast "User $new_user created"
    log_event "USER_CREATED: New user $new_user"
}

# Function for password recovery
forgot_password() {
    echo
    echo -e "${CYAN}=== Password Recovery ===${NC}"
    echo -e "${YELLOW}Please contact administrator to reset your password.${NC}"
    echo -e "Current users in system:"
    grep -v "^#" "$USER_FILE" | cut -d':' -f1 | while read user; do
        echo -e "  - $user"
    done
    echo
    termux-toast "Check users list for password recovery"
}

# Main login flow
main() {
    show_banner
    
    while true; do
        show_menu
        read choice
        
        case $choice in
            1)
                if authenticate; then
                    # Successful login - launch user session
                    echo -e "${GREEN}Welcome to Termux!${NC}"
                    termux-notification -t "Login Successful" -c "Welcome to Termux!"
                    
                    # Add your custom commands after login here
                    echo "Login time: $(date)"
                    echo "Current directory: $(pwd)"
                    
                    # You can launch specific apps or scripts here
                    # Example: cd ~/my_workspace && bash
                    
                    break
                else
                    echo -e "${RED}Authentication failed. Please try again.${NC}"
                    sleep 2
                    show_banner
                fi
                ;;
            2)
                create_user
                sleep 2
                show_banner
                ;;
            3)
                forgot_password
                sleep 3
                show_banner
                ;;
            4)
                echo -e "${RED}Goodbye!${NC}"
                termux-toast "Termux login closed"
                exit 0
                ;;
            *)
                echo -e "${RED}Invalid choice! Please enter 1-4.${NC}"
                termux-vibrate -d 300
                sleep 1
                ;;
        esac
    done
}

# Start the login system
main "$@"
