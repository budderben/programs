#!/data/data/com.termux/files/usr/bin/bash

# Termux Notebook with Reminders & Motivation
# Colorful note-taking with smart notifications
# Version: 4.0 - Enhanced & Organized

set -euo pipefail  # Exit on error, undefined variables, and pipe failures

# Colors
readonly RED='\033[0;31m'
readonly GREEN='\033[0;32m'
readonly YELLOW='\033[1;33m'
readonly BLUE='\033[0;34m'
readonly PURPLE='\033[0;35m'
readonly CYAN='\033[0;36m'
readonly WHITE='\033[1;37m'
readonly NC='\033[0m' # No Color

# Configuration - Hidden directory structure
readonly APP_DIR="$HOME/.notebook"
readonly NOTE_DIR="$APP_DIR/notes"
readonly DATA_DIR="$APP_DIR/data"
readonly REMINDER_FILE="$DATA_DIR/reminders.txt"
readonly MOTIVATION_FILE="$DATA_DIR/motivation_quotes.txt"
readonly DAILY_FILE="$DATA_DIR/daily_notes.txt"
readonly CONFIG_FILE="$DATA_DIR/config.txt"
readonly LOG_FILE="$DATA_DIR/notebook.log"
readonly QUICK_NOTES_FILE="$NOTE_DIR/quick_notes.txt"

# Motivation Quotes
readonly MOTIVATION_QUOTES=(
    "Believe you can and you're halfway there. - Theodore Roosevelt"
    "The only way to do great work is to love what you do. - Steve Jobs"
    "Don't watch the clock; do what it does. Keep going. - Sam Levenson"
    "Success is not final, failure is not fatal: it is the courage to continue that counts. - Winston Churchill"
    "The future belongs to those who believe in the beauty of their dreams. - Eleanor Roosevelt"
    "You are never too old to set another goal or to dream a new dream. - C.S. Lewis"
    "It does not matter how slowly you go as long as you do not stop. - Confucius"
    "Everything you've ever wanted is on the other side of fear. - George Addair"
    "The only limit to our realization of tomorrow will be our doubts of today. - Franklin D. Roosevelt"
    "The way to get started is to quit talking and begin doing. - Walt Disney"
    "Your time is limited, don't waste it living someone else's life. - Steve Jobs"
    "If you can dream it, you can do it. - Walt Disney"
    "The harder I work, the more luck I seem to have. - Thomas Jefferson"
    "Don't be afraid to give up the good to go for the great. - John D. Rockefeller"
    "Strive not to be a success, but rather to be of value. - Albert Einstein"
)

# Initialize notebook structure
initialize_notebook() {
    # Create hidden directory structure
    mkdir -p "$NOTE_DIR" "$DATA_DIR"
    
    # Create files if they don't exist
    touch "$REMINDER_FILE" "$DAILY_FILE" "$CONFIG_FILE" "$LOG_FILE" "$QUICK_NOTES_FILE"
    
    # Initialize motivation quotes file
    if [[ ! -s "$MOTIVATION_FILE" ]]; then
        printf "%s\n" "${MOTIVATION_QUOTES[@]}" > "$MOTIVATION_FILE"
    fi
    
    # Set default configuration
    if [[ ! -s "$CONFIG_FILE" ]]; then
        cat > "$CONFIG_FILE" <<EOF
MOTIVATION_INTERVAL=600
AUTO_MOTIVATION=true
REMINDER_SOUND=true
NOTIFICATION_ENABLED=true
AUTO_BACKUP=false
EOF
    fi
    
    log_action "Notebook initialized"
}

# Enhanced logging with rotation
log_action() {
    local message="$1"
    local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
    echo "[$timestamp] $message" >> "$LOG_FILE"
    
    # Rotate log if it exceeds 10000 lines
    local line_count=$(wc -l < "$LOG_FILE" 2>/dev/null || echo 0)
    if [[ $line_count -gt 10000 ]]; then
        tail -5000 "$LOG_FILE" > "$LOG_FILE.tmp"
        mv "$LOG_FILE.tmp" "$LOG_FILE"
        echo "[$timestamp] Log rotated" >> "$LOG_FILE"
    fi
}

# Display header with better formatting
show_header() {
    clear
    echo -e "${PURPLE}"
    echo "╔════════════════════════════════════════════════╗"
    echo "║           TERMUX NOTEBOOK v4.0                ║"
    echo "║       Your Personal Productivity Hub          ║"
    echo "╚════════════════════════════════════════════════╝"
    echo -e "${NC}"
    echo -e "${CYAN}Location: $NOTE_DIR${NC}"
    echo -e "${CYAN}Date: $(date '+%A, %B %d, %Y - %H:%M:%S')${NC}"
    echo "══════════════════════════════════════════════════"
}

# Read configuration value
get_config() {
    local key="$1"
    local default="${2:-}"
    local value=$(grep "^$key=" "$CONFIG_FILE" 2>/dev/null | cut -d'=' -f2)
    echo "${value:-$default}"
}

# Write configuration value
set_config() {
    local key="$1"
    local value="$2"
    
    if grep -q "^$key=" "$CONFIG_FILE" 2>/dev/null; then
        sed -i "s|^$key=.*|$key=$value|" "$CONFIG_FILE"
    else
        echo "$key=$value" >> "$CONFIG_FILE"
    fi
}

# Add a note with improved validation
add_note() {
    echo -e "${YELLOW}╔═══ Add New Note ═══╗${NC}"
    echo -n "Enter note title: "
    read -r title
    
    if [[ -z "$title" ]]; then
        echo -e "${RED}✗ Note title cannot be empty!${NC}"
        return 1
    fi
    
    # Sanitize filename
    local safe_title=$(echo "$title" | tr -cd '[:alnum:][:space:]_-' | tr '[:space:]' '_')
    local timestamp=$(date +%Y%m%d_%H%M%S)
    local note_file="$NOTE_DIR/${safe_title}_${timestamp}.txt"
    
    echo -e "${CYAN}Enter your note content (Ctrl+D when finished):${NC}"
    echo -e "${YELLOW}────────────────────────────────────${NC}"
    local note_content=$(cat)
    
    # Create note with metadata
    cat > "$note_file" <<EOF
Title: $title
Date: $(date '+%Y-%m-%d %H:%M:%S')
Tags: 
───────────────────────────────────────────
$note_content
EOF
    
    echo -e "${GREEN}✓ Note saved successfully!${NC}"
    echo -e "${CYAN}Location: $note_file${NC}"
    
    if command -v termux-toast &>/dev/null; then
        termux-toast "Note '$title' saved"
    fi
    
    log_action "NOTE_ADDED: $title"
}

# View notes with pagination
view_notes() {
    echo -e "${YELLOW}╔═══ Your Notes ═══╗${NC}"
    
    local notes=()
    while IFS= read -r -d '' file; do
        notes+=("$file")
    done < <(find "$NOTE_DIR" -maxdepth 1 -name "*.txt" -type f ! -name "quick_notes.txt" -print0 | sort -zr)
    
    if [[ ${#notes[@]} -eq 0 ]]; then
        echo -e "${YELLOW}No notes found! Create your first note.${NC}"
        return 1
    fi
    
    echo -e "${CYAN}Total notes: ${#notes[@]}${NC}"
    echo "────────────────────────────────────────────"
    
    for i in "${!notes[@]}"; do
        local title=$(grep "^Title: " "${notes[$i]}" 2>/dev/null | cut -d':' -f2- | sed 's/^ *//' || echo "Untitled")
        local date=$(grep "^Date: " "${notes[$i]}" 2>/dev/null | cut -d':' -f2- | sed 's/^ *//' || echo "Unknown date")
        echo -e "$((i+1)). ${GREEN}$title${NC}"
        echo -e "   ${YELLOW}$date${NC}"
    done
    
    echo "────────────────────────────────────────────"
    echo -n "Enter note number to view (0 to return): "
    read -r choice
    
    if [[ $choice =~ ^[0-9]+$ ]] && [[ $choice -ge 1 ]] && [[ $choice -le ${#notes[@]} ]]; then
        local selected_note="${notes[$((choice-1))]}"
        clear
        echo -e "${PURPLE}╔═══════════════════════════════════════════╗${NC}"
        local title=$(grep "^Title: " "$selected_note" | cut -d':' -f2-)
        echo -e "${PURPLE}║ $title${NC}"
        echo -e "${PURPLE}╚═══════════════════════════════════════════╝${NC}"
        local date=$(grep "^Date: " "$selected_note" | cut -d':' -f2-)
        echo -e "${YELLOW}Date: $date${NC}"
        echo -e "${BLUE}────────────────────────────────────────────${NC}"
        sed '1,4d' "$selected_note"
        echo -e "${BLUE}────────────────────────────────────────────${NC}"
        
        echo -e "\n${CYAN}Actions: [D]elete | [E]dit | [Enter] to return${NC}"
        read -r action
        case "${action,,}" in
            d)
                echo -n "Are you sure you want to delete this note? (y/N): "
                read -r confirm
                if [[ "${confirm,,}" == "y" ]]; then
                    rm "$selected_note"
                    echo -e "${GREEN}✓ Note deleted${NC}"
                    log_action "NOTE_DELETED: $title"
                fi
                ;;
            e)
                ${EDITOR:-nano} "$selected_note"
                echo -e "${GREEN}✓ Note updated${NC}"
                log_action "NOTE_EDITED: $title"
                ;;
        esac
    fi
}

# Add reminder with improved time handling
add_reminder() {
    echo -e "${YELLOW}╔═══ Add Reminder ═══╗${NC}"
    echo -n "Enter reminder title: "
    read -r reminder_title
    
    if [[ -z "$reminder_title" ]]; then
        echo -e "${RED}✗ Reminder title cannot be empty!${NC}"
        return 1
    fi
    
    echo -e "${CYAN}Enter reminder time:${NC}"
    echo "  - HH:MM (24-hour format)"
    echo "  - 'now' for immediate reminder"
    echo "  - '5m', '1h', '2h30m' for relative time"
    echo -n "Time: "
    read -r reminder_time
    
    local delay=0
    local formatted_time=""
    
    if [[ "$reminder_time" == "now" ]]; then
        formatted_time=$(date '+%H:%M')
        delay=0
    elif [[ "$reminder_time" =~ ^([0-9]+)m$ ]]; then
        # Minutes format
        delay=$((${BASH_REMATCH[1]} * 60))
        formatted_time=$(date -d "+${BASH_REMATCH[1]} minutes" '+%H:%M')
    elif [[ "$reminder_time" =~ ^([0-9]+)h([0-9]+)?m?$ ]]; then
        # Hours and optional minutes format
        local hours=${BASH_REMATCH[1]}
        local mins=${BASH_REMATCH[2]:-0}
        delay=$((hours * 3600 + mins * 60))
        formatted_time=$(date -d "+$hours hours +$mins minutes" '+%H:%M')
    elif [[ "$reminder_time" =~ ^[0-9]{2}:[0-9]{2}$ ]]; then
        # Absolute time format
        formatted_time="$reminder_time"
        local current_epoch=$(date +%s)
        local target_epoch=$(date -d "$(date +%Y-%m-%d) $reminder_time" +%s 2>/dev/null || date +%s)
        delay=$((target_epoch - current_epoch))
        
        if [[ $delay -lt 0 ]]; then
            target_epoch=$(date -d "tomorrow $reminder_time" +%s)
            delay=$((target_epoch - current_epoch))
        fi
    else
        echo -e "${RED}✗ Invalid time format!${NC}"
        return 1
    fi
    
    echo -n "Priority (1=Low, 3=Normal, 5=High) [3]: "
    read -r priority
    priority=${priority:-3}
    
    if ! [[ "$priority" =~ ^[1-5]$ ]]; then
        priority=3
    fi
    
    # Save reminder
    echo "$(date '+%Y-%m-%d %H:%M')|$formatted_time|$priority|$reminder_title" >> "$REMINDER_FILE"
    
    echo -e "${GREEN}✓ Reminder set for $formatted_time${NC}"
    
    # Schedule notification
    if [[ "$(get_config 'NOTIFICATION_ENABLED' 'true')" == "true" ]]; then
        (
            sleep "$delay"
            if command -v termux-notification &>/dev/null; then
                termux-notification -t "⏰ REMINDER" -c "$reminder_title" --priority high
            fi
            if command -v termux-vibrate &>/dev/null; then
                termux-vibrate -d 1000
            fi
            if [[ "$(get_config 'REMINDER_SOUND' 'true')" == "true" ]] && command -v termux-tts-speak &>/dev/null; then
                termux-tts-speak "Reminder: $reminder_title"
            fi
            # Remove from file after triggering
            sed -i "/$reminder_title/d" "$REMINDER_FILE"
        ) &
    fi
    
    log_action "REMINDER_ADDED: $reminder_title at $formatted_time (priority: $priority)"
}

# View reminders with better formatting
view_reminders() {
    echo -e "${YELLOW}╔═══ Pending Reminders ═══╗${NC}"
    
    if [[ ! -s "$REMINDER_FILE" ]]; then
        echo -e "${GREEN}No pending reminders. All clear! ✓${NC}"
        return 0
    fi
    
    echo -e "${CYAN}Time  │ Pri │ Reminder${NC}"
    echo "──────┼─────┼─────────────────────────────"
    
    local count=0
    while IFS='|' read -r date time priority title; do
        ((count++))
        case $priority in
            1) color=$GREEN ;;
            2) color=$BLUE ;;
            3) color=$YELLOW ;;
            4) color=$RED ;;
            5) color=$PURPLE ;;
            *) color=$NC ;;
        esac
        printf "${CYAN}%-5s${NC} │ ${color}%-3s${NC} │ %s\n" "$time" "$priority" "$title"
    done < <(sort "$REMINDER_FILE")
    
    echo -e "${CYAN}Total: $count reminder(s)${NC}"
    
    echo -e "\n${YELLOW}[C]lear all | [D]elete specific | [Enter] to return${NC}"
    read -r action
    
    case "${action,,}" in
        c)
            echo -n "Clear all reminders? (y/N): "
            read -r confirm
            if [[ "${confirm,,}" == "y" ]]; then
                > "$REMINDER_FILE"
                echo -e "${GREEN}✓ All reminders cleared${NC}"
                log_action "REMINDERS_CLEARED"
            fi
            ;;
        d)
            echo -n "Enter reminder number to delete: "
            read -r num
            if [[ "$num" =~ ^[0-9]+$ ]] && [[ $num -ge 1 ]] && [[ $num -le $count ]]; then
                sed -i "${num}d" "$REMINDER_FILE"
                echo -e "${GREEN}✓ Reminder deleted${NC}"
            fi
            ;;
    esac
}

# Show random motivation quote
show_motivation() {
    local quotes=()
    while IFS= read -r line; do
        [[ -n "$line" ]] && quotes+=("$line")
    done < "$MOTIVATION_FILE"
    
    if [[ ${#quotes[@]} -eq 0 ]]; then
        quotes=("${MOTIVATION_QUOTES[@]}")
    fi
    
    local random_index=$((RANDOM % ${#quotes[@]}))
    local quote="${quotes[$random_index]}"
    
    echo -e "${PURPLE}╔════════════════════════════════════════════╗${NC}"
    echo -e "${PURPLE}║        💫 DAILY MOTIVATION 💫             ║${NC}"
    echo -e "${PURPLE}╚════════════════════════════════════════════╝${NC}"
    echo -e "${CYAN}$quote${NC}"
    echo
    
    if [[ "$(get_config 'AUTO_MOTIVATION' 'true')" == "true" ]] && command -v termux-notification &>/dev/null; then
        termux-notification -t "🌟 Motivation" -c "$quote" --id "motivation" --priority low
    fi
}

# Start background motivation service
start_motivation_service() {
    local interval=$(get_config "MOTIVATION_INTERVAL" "600")
    local pid_file="$DATA_DIR/motivation.pid"
    
    # Check if service is already running
    if [[ -f "$pid_file" ]]; then
        local old_pid=$(cat "$pid_file")
        if ps -p "$old_pid" &>/dev/null; then
            echo -e "${YELLOW}Motivation service is already running (PID: $old_pid)${NC}"
            return 0
        fi
    fi
    
    # Start service in background
    (
        echo $$ > "$pid_file"
        while true; do
            show_motivation
            sleep "$interval"
        done
    ) &
    
    echo -e "${GREEN}✓ Motivation service started${NC}"
    echo -e "${CYAN}Interval: Every $interval seconds${NC}"
    echo -e "${YELLOW}To stop: kill \$(cat $pid_file)${NC}"
    log_action "MOTIVATION_SERVICE: Started (${interval}s interval)"
}

# Add daily journal entry
add_daily_journal() {
    echo -e "${YELLOW}╔═══ Daily Journal ═══╗${NC}"
    echo -e "${CYAN}Date: $(date '+%A, %B %d, %Y')${NC}"
    echo
    
    echo -e "${GREEN}How are you feeling today?${NC}"
    echo -n "➤ "
    read -r feeling
    
    echo -e "${GREEN}What are your main goals for today?${NC}"
    echo -n "➤ "
    read -r goals
    
    echo -e "${GREEN}Any notes or thoughts?${NC}"
    echo -n "➤ "
    read -r notes
    
    local journal_entry="
╔══════════════════════════════════════╗
  $(date '+%A, %B %d, %Y')
╚══════════════════════════════════════╝
Mood: $feeling
Goals: $goals
Notes: $notes
────────────────────────────────────────
"
    
    echo "$journal_entry" >> "$DAILY_FILE"
    echo -e "${GREEN}✓ Daily journal saved${NC}"
    
    if command -v termux-toast &>/dev/null; then
        termux-toast "Daily journal entry saved"
    fi
    
    log_action "JOURNAL_ADDED: $(date '+%Y-%m-%d')"
}

# View journal entries
view_journal() {
    echo -e "${YELLOW}╔═══ Daily Journal ═══╗${NC}"
    
    if [[ ! -s "$DAILY_FILE" ]]; then
        echo -e "${YELLOW}No journal entries yet. Start your first entry!${NC}"
        return 1
    fi
    
    echo -e "${CYAN}How many recent entries to view?${NC}"
    echo -n "Enter number [5]: "
    read -r num_entries
    num_entries=${num_entries:-5}
    
    if ! [[ "$num_entries" =~ ^[0-9]+$ ]]; then
        num_entries=5
    fi
    
    local line_count=$((num_entries * 10))
    tail -"$line_count" "$DAILY_FILE"
    
    echo -e "\n${YELLOW}[E]xport | [Enter] to return${NC}"
    read -r action
    
    if [[ "${action,,}" == "e" ]]; then
        local export_file="$HOME/journal_export_$(date +%Y%m%d).txt"
        cp "$DAILY_FILE" "$export_file"
        echo -e "${GREEN}✓ Journal exported to: $export_file${NC}"
    fi
}

# Search notes with grep
search_notes() {
    echo -e "${YELLOW}╔═══ Search Notes ═══╗${NC}"
    echo -n "Enter search term: "
    read -r search_term
    
    if [[ -z "$search_term" ]]; then
        echo -e "${RED}✗ Search term cannot be empty!${NC}"
        return 1
    fi
    
    echo -e "${CYAN}Searching for: \"$search_term\"${NC}"
    echo "────────────────────────────────────────────"
    
    local count=0
    while IFS= read -r -d '' file; do
        if grep -q -i "$search_term" "$file"; then
            ((count++))
            local title=$(grep "^Title: " "$file" 2>/dev/null | cut -d':' -f2- | sed 's/^ *//' || basename "$file")
            local date=$(grep "^Date: " "$file" 2>/dev/null | cut -d':' -f2- | sed 's/^ *//')
            echo -e "${GREEN}$count. $title${NC}"
            echo -e "   ${YELLOW}$date${NC}"
            echo -e "   ${CYAN}Match: $(grep -i -m1 "$search_term" "$file" | sed 's/^[[:space:]]*//')${NC}"
            echo
        fi
    done < <(find "$NOTE_DIR" -name "*.txt" -type f -print0)
    
    if [[ $count -eq 0 ]]; then
        echo -e "${YELLOW}No results found for: \"$search_term\"${NC}"
    else
        echo -e "${GREEN}Found $count result(s)${NC}"
    fi
}

# Manage settings
manage_settings() {
    while true; do
        clear
        echo -e "${YELLOW}╔═══ Notebook Settings ═══╗${NC}"
        echo
        
        local interval=$(get_config "MOTIVATION_INTERVAL" "600")
        local auto_motivation=$(get_config "AUTO_MOTIVATION" "true")
        local reminder_sound=$(get_config "REMINDER_SOUND" "true")
        local notifications=$(get_config "NOTIFICATION_ENABLED" "true")
        local auto_backup=$(get_config "AUTO_BACKUP" "false")
        
        echo -e "1. Motivation interval: ${GREEN}${interval}s ($(($interval / 60)) minutes)${NC}"
        echo -e "2. Auto motivation notifications: ${GREEN}$auto_motivation${NC}"
        echo -e "3. Reminder sound: ${GREEN}$reminder_sound${NC}"
        echo -e "4. All notifications: ${GREEN}$notifications${NC}"
        echo -e "5. Auto backup: ${GREEN}$auto_backup${NC}"
        echo -e "6. View recent logs"
        echo -e "7. View statistics"
        echo -e "8. Export all data"
        echo -e "9. Clear all data"
        echo -e "0. Return to main menu"
        echo
        echo -n "Choose option [0-9]: "
        read -r setting_choice
        
        case $setting_choice in
            1)
                echo -n "Enter new interval (seconds, min 60): "
                read -r new_interval
                if [[ "$new_interval" =~ ^[0-9]+$ ]] && [[ $new_interval -ge 60 ]]; then
                    set_config "MOTIVATION_INTERVAL" "$new_interval"
                    echo -e "${GREEN}✓ Interval updated to ${new_interval}s${NC}"
                else
                    echo -e "${RED}✗ Invalid interval (must be >= 60)${NC}"
                fi
                ;;
            2)
                [[ "$auto_motivation" == "true" ]] && set_config "AUTO_MOTIVATION" "false" || set_config "AUTO_MOTIVATION" "true"
                echo -e "${GREEN}✓ Auto motivation toggled${NC}"
                ;;
            3)
                [[ "$reminder_sound" == "true" ]] && set_config "REMINDER_SOUND" "false" || set_config "REMINDER_SOUND" "true"
                echo -e "${GREEN}✓ Reminder sound toggled${NC}"
                ;;
            4)
                [[ "$notifications" == "true" ]] && set_config "NOTIFICATION_ENABLED" "false" || set_config "NOTIFICATION_ENABLED" "true"
                echo -e "${GREEN}✓ Notifications toggled${NC}"
                ;;
            5)
                [[ "$auto_backup" == "true" ]] && set_config "AUTO_BACKUP" "false" || set_config "AUTO_BACKUP" "true"
                echo -e "${GREEN}✓ Auto backup toggled${NC}"
                ;;
            6)
                echo -e "${CYAN}═══ Recent Logs (last 30 lines) ═══${NC}"
                tail -30 "$LOG_FILE"
                echo -e "\n${YELLOW}Press Enter to continue...${NC}"
                read -r
                ;;
            7)
                show_statistics
                ;;
            8)
                export_all_data
                ;;
            9)
                clear_all_data
                ;;
            0)
                return 0
                ;;
            *)
                echo -e "${RED}✗ Invalid option${NC}"
                ;;
        esac
        
        sleep 1
    done
}

# Show statistics
show_statistics() {
    clear
    echo -e "${PURPLE}╔═══ Notebook Statistics ═══╗${NC}"
    echo
    
    local note_count=$(find "$NOTE_DIR" -name "*.txt" -type f ! -name "quick_notes.txt" | wc -l)
    local reminder_count=$(wc -l < "$REMINDER_FILE" 2>/dev/null || echo 0)
    local journal_entries=$(grep -c "^╔══" "$DAILY_FILE" 2>/dev/null || echo 0)
    local quick_notes=$(wc -l < "$QUICK_NOTES_FILE" 2>/dev/null || echo 0)
    local total_size=$(du -sh "$APP_DIR" 2>/dev/null | cut -f1)
    
    echo -e "${CYAN}📝 Total Notes:${NC} ${GREEN}$note_count${NC}"
    echo -e "${CYAN}⏰ Pending Reminders:${NC} ${GREEN}$reminder_count${NC}"
    echo -e "${CYAN}📖 Journal Entries:${NC} ${GREEN}$journal_entries${NC}"
    echo -e "${CYAN}⚡ Quick Notes:${NC} ${GREEN}$quick_notes${NC}"
    echo -e "${CYAN}💾 Total Storage:${NC} ${GREEN}$total_size${NC}"
    echo -e "${CYAN}📍 Data Location:${NC} ${GREEN}$APP_DIR${NC}"
    
    echo -e "\n${YELLOW}Press Enter to continue...${NC}"
    read -r
}

# Export all data
export_all_data() {
    local export_dir="$HOME/notebook_export_$(date +%Y%m%d_%H%M%S)"
    
    echo -e "${YELLOW}Exporting all data to: $export_dir${NC}"
    
    mkdir -p "$export_dir"
    cp -r "$NOTE_DIR" "$export_dir/"
    cp -r "$DATA_DIR" "$export_dir/"
    
    # Create README
    cat > "$export_dir/README.txt" <<EOF
Notebook Export
Date: $(date '+%Y-%m-%d %H:%M:%S')
Total Notes: $(find "$NOTE_DIR" -name "*.txt" -type f ! -name "quick_notes.txt" | wc -l)
Reminders: $(wc -l < "$REMINDER_FILE" 2>/dev/null || echo 0)
Journal Entries: $(grep -c "^╔══" "$DAILY_FILE" 2>/dev/null || echo 0)

Directory Structure:
- notes/: All your notes
- data/: Configuration, reminders, journal, logs
EOF
    
    echo -e "${GREEN}✓ Export completed!${NC}"
    echo -e "${CYAN}Location: $export_dir${NC}"
    log_action "DATA_EXPORTED: $export_dir"
    
    sleep 2
}

# Clear all data with confirmation
clear_all_data() {
    clear
    echo -e "${RED}╔═══════════════════════════════════════╗${NC}"
    echo -e "${RED}║  ⚠️  CLEAR ALL DATA WARNING ⚠️       ║${NC}"
    echo -e "${RED}╚═══════════════════════════════════════╝${NC}"
    echo
    echo -e "${YELLOW}This will permanently delete:${NC}"
    echo -e "  • All notes"
    echo -e "  • All reminders"
    echo -e "  • All journal entries"
    echo -e "  • All quick notes"
    echo -e "  • Configuration files"
    echo -e "  • Logs"
    echo
    echo -e "${RED}This action CANNOT be undone!${NC}"
    echo
    echo -n "Type 'DELETE EVERYTHING' to confirm: "
    read -r confirmation
    
    if [[ "$confirmation" == "DELETE EVERYTHING" ]]; then
        rm -rf "$NOTE_DIR"/*.txt
        rm -rf "$DATA_DIR"/*
        initialize_notebook
        echo -e "${GREEN}✓ All data cleared${NC}"
        log_action "ALL_DATA_CLEARED"
        sleep 2
    else
        echo -e "${YELLOW}Operation cancelled${NC}"
        sleep 1
    fi
}

# Add quick note
quick_note() {
    echo -e "${YELLOW}╔═══ Quick Note ═══╗${NC}"
    echo -n "Enter quick note: "
    read -r quick_note_text
    
    if [[ -n "$quick_note_text" ]]; then
        local timestamp=$(date '+%Y-%m-%d %H:%M:%S')
        echo "[$timestamp] $quick_note_text" >> "$QUICK_NOTES_FILE"
        echo -e "${GREEN}✓ Quick note saved${NC}"
        
        if command -v termux-toast &>/dev/null; then
            termux-toast "Quick note saved"
        fi
        
        log_action "QUICK_NOTE: $quick_note_text"
    else
        echo -e "${RED}✗ Note cannot be empty${NC}"
    fi
}

# View quick notes
view_quick_notes() {
    echo -e "${YELLOW}╔═══ Quick Notes ═══╗${NC}"
    
    if [[ ! -s "$QUICK_NOTES_FILE" ]]; then
        echo -e "${YELLOW}No quick notes yet.${NC}"
        return 1
    fi
    
    echo -e "${CYAN}Recent quick notes (last 20):${NC}"
    echo "────────────────────────────────────────────"
    tail -20 "$QUICK_NOTES_FILE"
    echo "────────────────────────────────────────────"
    
    echo -e "\n${YELLOW}[C]lear all | [E]xport | [Enter] to return${NC}"
    read -r action
    
    case "${action,,}" in
        c)
            echo -n "Clear all quick notes? (y/N): "
            read -r confirm
            if [[ "${confirm,,}" == "y" ]]; then
                > "$QUICK_NOTES_FILE"
                echo -e "${GREEN}✓ All quick notes cleared${NC}"
                log_action "QUICK_NOTES_CLEARED"
            fi
            ;;
        e)
            local export_file="$HOME/quick_notes_$(date +%Y%m%d).txt"
            cp "$QUICK_NOTES_FILE" "$export_file"
            echo -e "${GREEN}✓ Quick notes exported to: $export_file${NC}"
            ;;
    esac
}

# Backup function
create_backup() {
    local backup_dir="$APP_DIR/backups"
    mkdir -p "$backup_dir"
    
    local backup_file="$backup_dir/backup_$(date +%Y%m%d_%H%M%S).tar.gz"
    
    echo -e "${YELLOW}Creating backup...${NC}"
    
    tar -czf "$backup_file" -C "$APP_DIR" notes data 2>/dev/null
    
    if [[ -f "$backup_file" ]]; then
        echo -e "${GREEN}✓ Backup created: $backup_file${NC}"
        log_action "BACKUP_CREATED: $backup_file"
        
        # Keep only last 5 backups
        local backup_count=$(ls -1 "$backup_dir"/backup_*.tar.gz 2>/dev/null | wc -l)
        if [[ $backup_count -gt 5 ]]; then
            ls -1t "$backup_dir"/backup_*.tar.gz | tail -n +6 | xargs rm -f
            echo -e "${CYAN}Old backups cleaned (keeping last 5)${NC}"
        fi
    else
        echo -e "${RED}✗ Backup failed${NC}"
    fi
}

# Restore from backup
restore_backup() {
    local backup_dir="$APP_DIR/backups"
    
    if [[ ! -d "$backup_dir" ]]; then
        echo -e "${YELLOW}No backups found${NC}"
        return 1
    fi
    
    echo -e "${YELLOW}╔═══ Available Backups ═══╗${NC}"
    
    local backups=()
    while IFS= read -r -d '' file; do
        backups+=("$file")
    done < <(find "$backup_dir" -name "backup_*.tar.gz" -print0 | sort -zr)
    
    if [[ ${#backups[@]} -eq 0 ]]; then
        echo -e "${YELLOW}No backups found${NC}"
        return 1
    fi
    
    for i in "${!backups[@]}"; do
        local filename=$(basename "${backups[$i]}")
        local size=$(du -h "${backups[$i]}" | cut -f1)
        echo -e "$((i+1)). ${CYAN}$filename${NC} (${GREEN}$size${NC})"
    done
    
    echo -n "Select backup to restore (0 to cancel): "
    read -r choice
    
    if [[ $choice =~ ^[0-9]+$ ]] && [[ $choice -ge 1 ]] && [[ $choice -le ${#backups[@]} ]]; then
        echo -e "${RED}⚠️  This will replace all current data!${NC}"
        echo -n "Continue? (y/N): "
        read -r confirm
        
        if [[ "${confirm,,}" == "y" ]]; then
            local selected_backup="${backups[$((choice-1))]}"
            tar -xzf "$selected_backup" -C "$APP_DIR"
            echo -e "${GREEN}✓ Backup restored successfully${NC}"
            log_action "BACKUP_RESTORED: $(basename "$selected_backup")"
        fi
    fi
}

# Show main menu
show_menu() {
    echo
    echo -e "${BLUE}╔════════════════════════════════════════╗${NC}"
    echo -e "${BLUE}║          NOTEBOOK MENU                ║${NC}"
    echo -e "${BLUE}╚════════════════════════════════════════╝${NC}"
    echo
    echo -e "  ${GREEN}1.${NC}  📝 Add Note"
    echo -e "  ${GREEN}2.${NC}  📋 View Notes"
    echo -e "  ${GREEN}3.${NC}  ⏰ Add Reminder"
    echo -e "  ${GREEN}4.${NC}  🔔 View Reminders"
    echo -e "  ${GREEN}5.${NC}  📖 Daily Journal Entry"
    echo -e "  ${GREEN}6.${NC}  📚 View Journal"
    echo -e "  ${GREEN}7.${NC}  ⚡ Quick Note"
    echo -e "  ${GREEN}8.${NC}  👁️  View Quick Notes"
    echo -e "  ${GREEN}9.${NC}  🔍 Search Notes"
    echo -e "  ${GREEN}10.${NC} 💫 Show Motivation"
    echo -e "  ${GREEN}11.${NC} 🚀 Start Motivation Service"
    echo -e "  ${GREEN}12.${NC} 💾 Create Backup"
    echo -e "  ${GREEN}13.${NC} 📥 Restore Backup"
    echo -e "  ${GREEN}14.${NC} ⚙️  Settings"
    echo -e "  ${RED}0.${NC}  🚪 Exit"
    echo
    echo -n "Enter your choice [0-14]: "
}

# Main function
main() {
    # Ensure Termux APIs are available
    if ! command -v termux-notification &>/dev/null; then
        echo -e "${YELLOW}⚠️  Termux:API not detected. Some features may not work.${NC}"
        echo -e "${YELLOW}Install with: pkg install termux-api${NC}"
        sleep 2
    fi
    
    initialize_notebook
    show_header
    
    # Show random motivation on start
    show_motivation
    echo
    
    while true; do
        show_menu
        read -r choice
        
        case $choice in
            1) add_note ;;
            2) view_notes ;;
            3) add_reminder ;;
            4) view_reminders ;;
            5) add_daily_journal ;;
            6) view_journal ;;
            7) quick_note ;;
            8) view_quick_notes ;;
            9) search_notes ;;
            10) show_motivation ;;
            11) start_motivation_service ;;
            12) create_backup ;;
            13) restore_backup ;;
            14) manage_settings ;;
            0)
                echo
                echo -e "${PURPLE}╔════════════════════════════════════════╗${NC}"
                echo -e "${PURPLE}║     Thank you for using Notebook!     ║${NC}"
                echo -e "${PURPLE}║        Stay productive! 🌟            ║${NC}"
                echo -e "${PURPLE}╚════════════════════════════════════════╝${NC}"
                
                if command -v termux-toast &>/dev/null; then
                    termux-toast "Stay motivated! See you soon! 🚀"
                fi
                
                log_action "APPLICATION_CLOSED"
                exit 0
                ;;
            *)
                echo -e "${RED}✗ Invalid choice! Please enter 0-14.${NC}"
                sleep 1
                ;;
        esac
        
        echo
        echo -e "${YELLOW}Press Enter to continue...${NC}"
        read -r
        show_header
    done
}

# Command line interface
case "${1:-}" in
    --note|-n)
        initialize_notebook
        add_note
        ;;
    --reminder|-r)
        initialize_notebook
        add_reminder
        ;;
    --journal|-j)
        initialize_notebook
        add_daily_journal
        ;;
    --motivation|-m)
        initialize_notebook
        show_motivation
        ;;
    --service|-s)
        initialize_notebook
        start_motivation_service
        ;;
    --quick|-q)
        initialize_notebook
        quick_note
        ;;
    --search)
        initialize_notebook
        search_notes
        ;;
    --backup|-b)
        initialize_notebook
        create_backup
        ;;
    --restore)
        initialize_notebook
        restore_backup
        ;;
    --stats)
        initialize_notebook
        show_statistics
        ;;
    --help|-h)
        echo -e "${CYAN}╔════════════════════════════════════════════╗${NC}"
        echo -e "${CYAN}║       TERMUX NOTEBOOK - USAGE GUIDE       ║${NC}"
        echo -e "${CYAN}╚════════════════════════════════════════════╝${NC}"
        echo
        echo -e "${YELLOW}Interactive Mode:${NC}"
        echo "  ./notebook.sh                 Launch interactive menu"
        echo
        echo -e "${YELLOW}Quick Commands:${NC}"
        echo "  -n, --note                    Add new note"
        echo "  -r, --reminder                Add reminder"
        echo "  -j, --journal                 Add journal entry"
        echo "  -m, --motivation              Show motivation quote"
        echo "  -s, --service                 Start motivation service"
        echo "  -q, --quick                   Add quick note"
        echo "  --search                      Search notes"
        echo "  -b, --backup                  Create backup"
        echo "  --restore                     Restore from backup"
        echo "  --stats                       Show statistics"
        echo "  -h, --help                    Show this help"
        echo
        echo -e "${YELLOW}Data Location:${NC}"
        echo "  All files stored in: ${GREEN}~/.notebook/${NC}"
        echo "  Notes: ${GREEN}~/.notebook/notes/${NC}"
        echo "  Data: ${GREEN}~/.notebook/data/${NC}"
        echo
        echo -e "${YELLOW}Examples:${NC}"
        echo "  ./notebook.sh --note          # Add a note quickly"
        echo "  ./notebook.sh --quick         # Add quick note"
        echo "  ./notebook.sh --stats         # View statistics"
        echo
        ;;
    --version|-v)
        echo "Termux Notebook v4.0"
        echo "Enhanced productivity tool for Termux"
        echo "Data location: $APP_DIR"
        ;;
    *)
        initialize_notebook
        main
        ;;
esac