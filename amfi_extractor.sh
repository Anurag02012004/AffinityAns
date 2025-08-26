#!/bin/bash

# AMFI NAV Data Extractor
# Extracts Scheme Name and Net Asset Value from AMFI NAV data
# Outputs to TSV format (Tab-Separated Values)
# 
# Usage: ./amfi_extractor.sh [-o output_file] [-j] [-h]
#   -o: Specify output filename (default: amfi_nav_data.tsv)  
#   -j: Also create JSON output
#   -h: Show help

# Configuration
URL="https://www.amfiindia.com/spages/NAVAll.txt"
OUTPUT_FILE="amfi_nav_data.tsv"
TEMP_FILE="nav_temp.txt"

# Colors for output
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to download data
download_data() {
    print_status "Downloading AMFI NAV data from $URL..."
    
    # Try wget first, then curl
    if command -v wget > /dev/null 2>&1; then
        if wget -q "$URL" -O "$TEMP_FILE"; then
            print_status "Data downloaded successfully using wget"
            return 0
        else
            print_error "Failed to download using wget"
            return 1
        fi
    elif command -v curl > /dev/null 2>&1; then
        if curl -s "$URL" -o "$TEMP_FILE"; then
            print_status "Data downloaded successfully using curl"
            return 0
        else
            print_error "Failed to download using curl"
            return 1
        fi
    else
        print_error "Neither wget nor curl is available"
        return 1
    fi
}

# Function to process the data
process_data() {
    print_status "Processing data and extracting Scheme Name and Asset Value..."
    
    # Create TSV header
    echo -e "Scheme_Name\tAsset_Value\tDate" > "$OUTPUT_FILE"
    
    # Process the data
    # Skip header line and filter valid data lines (contain semicolons and have NAV values)
    awk -F';' '
    BEGIN { 
        OFS="\t"
        count = 0
    }
    
    # Skip empty lines and header
    NF == 0 || /^Scheme Code/ { next }
    
    # Skip category headers (lines without proper semicolon structure)
    NF < 5 { next }
    
    # Skip lines that are category descriptions
    /^Open Ended/ || /^Close Ended/ || /^Interval/ { next }
    
    # Skip AMC names (lines with only one field or no NAV)
    NF < 6 || $5 == "" || $5 == "-" { next }
    
    # Process valid scheme lines
    NF >= 6 && $4 != "" && $5 != "" && $5 != "-" && $5 ~ /^[0-9]+\.?[0-9]*$/ {
        # Clean scheme name - remove extra spaces
        gsub(/^[ \t]+|[ \t]+$/, "", $4)
        
        # Clean NAV value
        gsub(/^[ \t]+|[ \t]+$/, "", $5)
        
        # Clean date
        gsub(/^[ \t]+|[ \t]+$/, "", $6)
        
        # Skip if scheme name is too short (likely invalid)
        if (length($4) > 10) {
            print $4, $5, $6
            count++
        }
    }
    
    END {
        printf "Processed %d valid schemes\n", count > "/dev/stderr"
    }
    ' "$TEMP_FILE" >> "$OUTPUT_FILE"
    
    local line_count=$(wc -l < "$OUTPUT_FILE")
    print_status "Extracted $((line_count - 1)) scheme records to $OUTPUT_FILE"
}

# Function to display statistics
show_statistics() {
    if [ -f "$OUTPUT_FILE" ]; then
        local total_schemes=$(tail -n +2 "$OUTPUT_FILE" | wc -l)
        local unique_schemes=$(tail -n +2 "$OUTPUT_FILE" | cut -f1 | sort -u | wc -l)
        
        print_status "Statistics:"
        echo "  Total schemes: $total_schemes"
        echo "  Unique scheme names: $unique_schemes"
        echo "  Output file: $OUTPUT_FILE"
        echo "  File size: $(du -h "$OUTPUT_FILE" | cut -f1)"
        
        # Show top 5 schemes by NAV
        print_status "Top 5 schemes by NAV:"
        echo -e "Scheme Name\tNAV\tDate"
        tail -n +2 "$OUTPUT_FILE" | sort -t$'\t' -k2 -nr | head -5 | \
        while IFS=$'\t' read -r scheme nav date; do
            printf "%-50s\t%s\t%s\n" "$scheme" "$nav" "$date"
        done
    fi
}

# Function to validate output
validate_output() {
    if [ ! -f "$OUTPUT_FILE" ]; then
        print_error "Output file not created"
        return 1
    fi
    
    local line_count=$(wc -l < "$OUTPUT_FILE")
    if [ "$line_count" -lt 2 ]; then
        print_error "No data extracted"
        return 1
    fi
    
    print_status "Validation passed - $((line_count - 1)) records extracted"
    return 0
}

# Function to cleanup
cleanup() {
    if [ -f "$TEMP_FILE" ]; then
        rm "$TEMP_FILE"
        print_status "Cleaned up temporary files"
    fi
}

# Function to convert to JSON (optional)
convert_to_json() {
    if [ ! -f "$OUTPUT_FILE" ]; then
        print_error "TSV file not found"
        return 1
    fi
    
    local json_file="${OUTPUT_FILE%.*}.json"
    print_status "Converting to JSON format: $json_file"
    
    # Create JSON structure
    echo '{' > "$json_file"
    echo '  "metadata": {' >> "$json_file"
    echo "    \"source\": \"$URL\"," >> "$json_file"
    echo "    \"extracted_at\": \"$(date -u +"%Y-%m-%dT%H:%M:%SZ")\"," >> "$json_file"
    echo "    \"total_schemes\": $(tail -n +2 "$OUTPUT_FILE" | wc -l)" >> "$json_file"
    echo '  },' >> "$json_file"
    echo '  "schemes": [' >> "$json_file"
    
    # Process data to JSON
    tail -n +2 "$OUTPUT_FILE" | awk -F'\t' '
    {
        gsub(/"/, "\\\"", $1)  # Escape quotes in scheme name
        if (NR > 1) printf ",\n"
        printf "    {\n"
        printf "      \"scheme_name\": \"%s\",\n", $1
        printf "      \"nav\": %s,\n", $2
        printf "      \"date\": \"%s\"\n", $3
        printf "    }"
    }
    END {
        if (NR > 0) printf "\n"
    }
    ' >> "$json_file"
    
    echo '  ]' >> "$json_file"
    echo '}' >> "$json_file"
    
    print_status "JSON file created: $json_file"
}

# Main execution
main() {
    print_status "AMFI NAV Data Extractor Started"
    print_status "================================"
    
    # Download data
    if ! download_data; then
        print_error "Failed to download data. Exiting."
        exit 1
    fi
    
    # Check if temp file has content
    if [ ! -s "$TEMP_FILE" ]; then
        print_error "Downloaded file is empty"
        cleanup
        exit 1
    fi
    
    # Process data
    process_data
    
    # Validate output
    if ! validate_output; then
        print_error "Data extraction failed"
        cleanup
        exit 1
    fi
    
    # Show statistics
    show_statistics
    
    # Ask user about JSON conversion
    if command -v read > /dev/null 2>&1; then
        echo
        read -p "Do you want to create a JSON version as well? (y/n): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            convert_to_json
        fi
    fi
    
    # Cleanup
    cleanup
    
    print_status "Processing completed successfully!"
    print_status "Output saved to: $OUTPUT_FILE"
}

# Handle script interruption
trap cleanup INT TERM

# Check if running in interactive mode or with parameters
if [[ "${BASH_SOURCE[0]}" == "${0}" ]]; then
    # Parse command line arguments
    while [[ $# -gt 0 ]]; do
        case $1 in
            -o|--output)
                OUTPUT_FILE="$2"
                shift 2
                ;;
            -j|--json)
                JSON_OUTPUT=true
                shift
                ;;
            -h|--help)
                echo "Usage: $0 [OPTIONS]"
                echo "Options:"
                echo "  -o, --output FILE    Specify output filename (default: amfi_nav_data.tsv)"
                echo "  -j, --json          Also create JSON output"
                echo "  -h, --help          Show this help message"
                exit 0
                ;;
            *)
                print_error "Unknown option: $1"
                exit 1
                ;;
        esac
    done
    
    # Run main function
    main
    
    # Create JSON if requested
    if [ "$JSON_OUTPUT" = true ]; then
        convert_to_json
    fi
fi