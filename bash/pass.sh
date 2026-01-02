#!/data/data/com.termux/files/usr/bin/bash

# Password Restore and Management Script
# Author: Termux Security Admin
# Version: 2.1

# Configuration
USER_FILE="$HOME/.termux_users"
BACKUP_DIR="$HOME/.termux_backups"
LOG_FILE="$HOME/.termux_password_restore.log"
ADMIN_EMAIL="admin@termux.local"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Create backup directory if it doesn't exist
mkdir -p "$BACKUP_DIR"

# Function to log activities
log_event() {
    echo "$(date '+%Y-%m-%d %H:%M:%S') - $1" >> "$LOG_FILE"
}

# Function to display header
show_header() {
    clear
    echo -e "${PURPLE}"
    echo "╔══════════════════════════════════════════════╗"
    echo "║           TERMUX PASSWORD MANAGER           ║"
    echo "║           Recovery & Reset Tool             ║"
    echo "╚══════════════════════════════════════════════╝"
    echo -e "${NC}"
}

# Function to hash password
hash_password() {
    local password=$1
    echo -n "$password" | sha256sum | cut -d' ' -f1
}

# Function to create backup
create_backup() {
    local backup_file="$BACKUP_DIR/users_backup_$(date +%Y%m%d_%H%M%S).bak"
    if [ -f "$USER_FILE" ]; then
        cp "$USER_FILE" "$backup_file"
        echo -e "${GREEN}✓ Backup created: $backup_file${NC}"
        log_event "BACKUP: Created backup $backup_file"
        return 0
    else
        echo -e "${RED}✗ User database not found!${NC}"
        return 1
    fi
}

# Function to restore from backup
restore_backup() {
    echo -e "${YELLOW}Available backups:${NC}"
    local backups=($(ls -1t "$BACKUP_DIR"/*.bak 2>/dev/null))
    
    if [ ${#backups[@]} -eq 0 ]; then
        echo -e "${RED}No backups found!${NC}"
        return 1
    fi
    
    for i in "${!backups[@]}"; do
        echo "  $((i+1)). ${backups[$i]}"
    done
    
    echo -n "Select backup to restore [1-${#backups[@]}]: "
    read choice
    
    if [[ $choice =~ ^[0-9]+$ ]] && [ $choice -ge 1 ] && [ $choice -le ${#backups[@]} ]; then
        local selected_backup="${backups[$((choice-1))]}"
        create_backup  # Backup current before restore
        cp "$selected_backup" "$USER_FILE"
        echo -e "${GREEN}✓ Database restored from: $selected_backup${NC}"
        log_event "RESTORE: Restored from $selected_backup"
        termux-toast "User database restored"
    else
        echo -e "${RED}Invalid selection!${NC}"
        return 1
    fi
}

# Function to reset user password
reset_user_password() {
    echo -e "${YELLOW}=== Reset User Password ===${NC}"
    
    if [ ! -f "$USER_FILE" ]; then
        echo -e "${RED}User database not found!${NC}"
        return 1
    fi
    
    echo -n "Enter username to reset: "
    read username
    
    if grep -q "^$username:" "$USER_FILE"; then
        # Show current user info
        local user_info=$(grep "^$username:" "$USER_FILE")
        local last_login=$(echo "$user_info" | cut -d':' -f3)
        echo -e "${CYAN}User found. Last login: $last_login${NC}"
        
        # Get new password
        echo -n "Enter new password: "
        read -s new_pass1
        echo
        echo -n "Confirm new password: "
        read -s new_pass2
        echo
        
        if [ "$new_pass1" != "$new_pass2" ]; then
            echo -e "${RED}Passwords don't match!${NC}"
            return 1
        fi
        
        if [ -z "$new_pass1" ]; then
            echo -e "${RED}Password cannot be empty!${NC}"
            return 1
        fi
        
        # Create backup before changes
        create_backup
        
        # Update password
        local hashed_pass=$(hash_password "$new_pass1")
        local temp_file=$(mktemp)
        
        while IFS=: read -r user pass last; do
            if [ "$user" = "$username" ]; then
                echo "$user:$hashed_pass:$last"
            else
                echo "$user:$pass:$last"
            fi
        done < "$USER_FILE" > "$temp_file"
        
        mv "$temp_file" "$USER_FILE"
        
        echo -e "${GREEN}✓ Password reset successfully for user: $username${NC}"
        echo -e "${YELLOW}New password: $new_pass1${NC}"
        termux-toast "Password reset for $username"
        log_event "PASSWORD_RESET: Reset password for $username"
        
    else
        echo -e "${RED}User '$username' not found!${NC}"
        echo -e "${CYAN}Available users:${NC}"
        grep -v "^#" "$USER_FILE" | cut -d':' -f1 | while read user; do
            echo "  - $user"
        done
        return 1
    fi
}

# Function to reset all passwords to default
reset_all_passwords() {
    echo -e "${RED}=== RESET ALL PASSWORDS ===${NC}"
    echo -e "${YELLOW}WARNING: This will reset ALL user passwords!${NC}"
    echo -e "${RED}This action cannot be undone!${NC}"
    
    echo -n "Are you sure? (yes/NO): "
    read confirmation
    
    if [ "$confirmation" = "yes" ]; then
        echo -n "Enter default password for all users: "
        read -s default_pass
        echo
        
        # Create backup
        create_backup
        
        local hashed_default=$(hash_password "$default_pass")
        local temp_file=$(mktemp)
        
        # Reset all passwords
        while IFS=: read -r user pass last; do
            if [[ $user != \#* ]]; then
                echo "$user:$hashed_default:$last"
                echo -e "${YELLOW}Reset password for: $user${NC}"
            else
                echo "$user:$pass:$last"
            fi
        done < "$USER_FILE" > "$temp_file"
        
        mv "$temp_file" "$USER_FILE"
        
        echo -e "${GREEN}✓ All passwords reset to: $default_pass${NC}"
        termux-notification -t "Password Reset" -c "All passwords have been reset"
        log_event "MASS_RESET: All passwords reset"
        
    else
        echo -e "${YELLOW}Operation cancelled.${NC}"
    fi
}

# Function to show password strength (FIXED VERSION)
check_password_strength() {
    local password=$1
    local score=0
    
    [ ${#password} -ge 8 ] && ((score++))
    [[ "$password" =~ [A-Z] ]] && ((score++))
    [[ "$password" =~ [a-z] ]] && ((score++))
    [[ "$password" =~ [0-9] ]] && ((score++))
    
    # Fixed special characters check - using character class
    if [[ "$password" =~ [!@#\$%^\&*\(\)_+\-] ]]; then
        ((score++))
    fi
    
    case $score in
        5) echo -e "${GREEN}Very Strong${NC}" ;;
        4) echo -e "${GREEN}Strong${NC}" ;;
        3) echo -e "${YELLOW}Moderate${NC}" ;;
        2) echo -e "${YELLOW}Weak${NC}" ;;
        *) echo -e "${RED}Very Weak${NC}" ;;
    esac
}

# Function to generate random password
generate_password() {
    local length=${1:-12}
    # Use a safer character set
    local password=$(tr -dc 'A-Za-z0-9!@#$%^' < /dev/urandom | head -c $length)
    echo "$password"
}

# Function to show user statistics
show_stats() {
    echo -e "${CYAN}=== User Statistics ===${NC}"
    
    if [ ! -f "$USER_FILE" ]; then
        echo -e "${RED}No user database found!${NC}"
        return 1
    fi
    
    local total_users=$(grep -v "^#" "$USER_FILE" | wc -l)
    local active_users=$(grep -v "^#" "$USER_FILE" | cut -d':' -f3 | grep $(date +%Y-%m-%d) | wc -l)
    
    echo "Total users: $total_users"
    echo "Active today: $active_users"
    echo "Backup files: $(ls -1 "$BACKUP_DIR"/*.bak 2>/dev/null | wc -l)"
    echo "Last activity: $(tail -1 "$LOG_FILE" 2>/dev/null || echo "No logs")"
}

# Function to recover admin access
recover_admin_access() {
    echo -e "${RED}=== EMERGENCY ADMIN RECOVERY ===${NC}"
    echo -e "${YELLOW}This will create a new admin user if you're locked out.${NC}"
    
    echo -n "Enter new admin username: "
    read new_admin
    echo -n "Enter new admin password: "
    read -s new_admin_pass
    echo
    
    local hashed_pass=$(hash_password "$new_admin_pass")
    
    # Add new admin user
    echo "$new_admin:$hashed_pass:$(date +%Y-%m-%d)" >> "$USER_FILE"
    
    echo -e "${GREEN}✓ Emergency admin user created:${NC}"
    echo -e "Username: $new_admin"
    echo -e "Password: $new_admin_pass"
    
    termux-vibrate -d 1000
    termux-notification -t "Admin Recovery" -c "New admin user created"
    log_event "EMERGENCY_RECOVERY: New admin user $new_admin created"
}

# Function to view logs
view_logs() {
    echo -e "${YELLOW}=== Recent Logs ===${NC}"
    if [ -f "$LOG_FILE" ]; then
        tail -20 "$LOG_FILE"
    else
        echo "No logs found"
    fi
}

# Main menu
show_menu() {
    echo
    echo -e "${BLUE}Password Management Options:${NC}"
    echo -e "1. ${GREEN}Reset Single User Password${NC}"
    echo -e "2. ${YELLOW}Reset All Passwords${NC}"
    echo -e "3. ${CYAN}Backup User Database${NC}"
    echo -e "4. ${PURPLE}Restore from Backup${NC}"
    echo -e "5. ${BLUE}Generate Random Password${NC}"
    echo -e "6. ${GREEN}Show User Statistics${NC}"
    echo -e "7. ${RED}Emergency Admin Recovery${NC}"
    echo -e "8. ${YELLOW}View Logs${NC}"
    echo -e "0. ${RED}Exit${NC}"
    echo -n "Enter your choice [0-8]: "
}

# Main function
main() {
    show_header
    
    # Check if user database exists
    if [ ! -f "$USER_FILE" ]; then
        echo -e "${RED}No user database found at $USER_FILE${NC}"
        echo -e "${YELLOW}Please run the login script first to create the database.${NC}"
        exit 1
    fi
    
    while true; do
        show_menu
        read choice
        
        case $choice in
            1)
                reset_user_password
                ;;
            2)
                reset_all_passwords
                ;;
            3)
                create_backup
                ;;
            4)
                restore_backup
                ;;
            5)
                echo -e "${CYAN}Generated password: $(generate_password)${NC}"
                echo -e "Strength: $(check_password_strength "$(generate_password)")"
                ;;
            6)
                show_stats
                ;;
            7)
                recover_admin_access
                ;;
            8)
                view_logs
                ;;
            0)
                echo -e "${GREEN}Goodbye!${NC}"
                exit 0
                ;;
            *)
                echo -e "${RED}Invalid choice! Please enter 0-8.${NC}"
                termux-vibrate -d 300
                ;;
        esac
        
        echo
        echo -e "${YELLOW}Press Enter to continue...${NC}"
        read
        show_header
    done
}

# Check for command line arguments
case "$1" in
    "--reset-user")
        reset_user_password
        ;;
    "--backup")
        create_backup
        ;;
    "--restore")
        restore_backup
        ;;
    "--emergency")
        recover_admin_access
        ;;
    "--stats")
        show_stats
        ;;
    "--help"|"-h")
        echo -e "${YELLOW}Usage:${NC}"
        echo "  $0                      - Interactive mode"
        echo "  $0 --reset-user         - Reset user password"
        echo "  $0 --backup             - Create backup"
        echo "  $0 --restore            - Restore from backup"
        echo "  $0 --emergency          - Emergency admin recovery"
        echo "  $0 --stats              - Show statistics"
        echo "  $0 --help               - Show this help"
        ;;
    *)
        main
        ;;
esac
