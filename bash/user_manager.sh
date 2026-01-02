#!/data/data/com.termux/files/usr/bin/bash

# User Management Script
USER_FILE="$HOME/.termux_users"

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

show_help() {
    echo -e "${YELLOW}Termux User Manager${NC}"
    echo "Usage: $0 [command]"
    echo
    echo "Commands:"
    echo "  list     - List all users"
    echo "  add      - Add new user"
    echo "  delete   - Delete user"
    echo "  reset    - Reset user password"
    echo "  backup   - Backup user database"
    echo "  restore  - Restore user database"
}

list_users() {
    echo -e "${YELLOW}=== Registered Users ===${NC}"
    if [ ! -f "$USER_FILE" ]; then
        echo -e "${RED}No user database found!${NC}"
        return 1
    fi
    
    echo -e "${GREEN}Username | Last Login${NC}"
    echo "-------------------"
    grep -v "^#" "$USER_FILE" | while IFS=: read -r user pass last_login; do
        echo "$user | $last_login"
    done
}

add_user() {
    echo -n "Enter username: "
    read username
    
    if grep -q "^$username:" "$USER_FILE"; then
        echo -e "${RED}User already exists!${NC}"
        return 1
    fi
    
    echo -n "Enter password: "
    read -s password
    echo
    echo -n "Confirm password: "
    read -s password2
    echo
    
    if [ "$password" != "$password2" ]; then
        echo -e "${RED}Passwords don't match!${NC}"
        return 1
    fi
    
    local hashed_pass=$(echo -n "$password" | sha256sum | cut -d' ' -f1)
    echo "$username:$hashed_pass:$(date +%Y-%m-%d)" >> "$USER_FILE"
    echo -e "${GREEN}User $username added successfully!${NC}"
}

delete_user() {
    echo -n "Enter username to delete: "
    read username
    
    if grep -q "^$username:" "$USER_FILE"; then
        grep -v "^$username:" "$USER_FILE" > "${USER_FILE}.tmp"
        mv "${USER_FILE}.tmp" "$USER_FILE"
        echo -e "${GREEN}User $username deleted!${NC}"
    else
        echo -e "${RED}User not found!${NC}"
    fi
}

backup_users() {
    local backup_file="$HOME/termux_users_backup_$(date +%Y%m%d_%H%M%S).bak"
    cp "$USER_FILE" "$backup_file"
    echo -e "${GREEN}User database backed up to: $backup_file${NC}"
}

case "$1" in
    "list")
        list_users
        ;;
    "add")
        add_user
        ;;
    "delete")
        delete_user
        ;;
    "backup")
        backup_users
        ;;
    *)
        show_help
        ;;
esac
