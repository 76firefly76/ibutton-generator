import random
import time
import os

# --- Protocol Specifications ---
# Protocol: (length_bytes, family_code_hex, description)
PROTOCOLS = {
    "DS1990A": (8, "01", "Dallas DS1990A (8-byte, 01 family code)"),
    "DS1420": (8, "81", "Dallas DS1420 (8-byte, 81 family code)"),
    "CYFRAL": (4, None, "Cyfral (4-byte, no family code/CRC)"),
    "METAKOM": (4, None, "Metakom (4-byte, no family code/CRC)"),
}

# --- Utility Functions ---

def crc8(data):
    """Calculates the 1-Wire CRC8 for the first 7 bytes of data (Dallas/Maxim standard)."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x01:
                # The 1-Wire CRC polynomial is x^8 + x^5 + x^4 + 1 (0x8C)
                crc = (crc >> 1) ^ 0x8C
            else:
                crc >>= 1
            # Mask to keep it 8-bit, as Python integers are arbitrary precision
            crc &= 0xFF
    return crc

def hex_to_bytes(hex_str):
    """Converts a hex string to a list of integer bytes."""
    return [int(hex_str[i:i+2], 16) for i in range(0, len(hex_str), 2)]

def bytes_to_hex(byte_list):
    """Converts a list of integer bytes to a hex string."""
    return "".join(f"{b:02X}" for b in byte_list)

# --- Generation Functions ---

def generate_dallas_key(family_code, serial_number_hex):
    """Generates a complete 8-byte Dallas key with correct CRC."""
    family_byte = int(family_code, 16)
    # The serial number is 6 bytes (12 hex chars)
    serial_bytes = hex_to_bytes(serial_number_hex.zfill(12))
    # Data for CRC is: Family Code (1 byte) + Serial Number (6 bytes)
    data_for_crc = [family_byte] + serial_bytes
    calculated_crc = crc8(data_for_crc)
    # Full key is: Family Code (1 byte) + Serial Number (6 bytes) + CRC (1 byte)
    full_key_bytes = data_for_crc + [calculated_crc]
    return bytes_to_hex(full_key_bytes)

def generate_random_key(length_bytes):
    """Generates a random key of specified length."""
    random_bytes = [random.randint(0, 255) for _ in range(length_bytes)]
    return bytes_to_hex(random_bytes)

def generate_sequential_keys(start_hex, count, length_bytes, family_code=None):
    """Generates a list of sequential keys."""
    keys = []
    
    if family_code is not None:
        # Dallas protocol (6-byte serial number)
        start_int = int(start_hex.zfill(12), 16)
        max_int = 0xFFFFFFFFFFFF # 6 bytes
        
        for i in range(count):
            current_serial_int = start_int + i
            if current_serial_int > max_int:
                break
            
            serial_hex = f"{current_serial_int:012X}"
            keys.append(generate_dallas_key(family_code, serial_hex))
            
    else:
        # Cyfral/Metakom (4-byte key)
        start_int = int(start_hex.zfill(8), 16)
        max_int = 0xFFFFFFFF # 4 bytes
        
        for i in range(count):
            current_int = start_int + i
            if current_int > max_int:
                break
            
            keys.append(f"{current_int:08X}")
            
    return keys

def generate_pattern_keys(pattern_hex, count, length_bytes, family_code=None):
    """Generates keys by replacing 'X' in the pattern with sequential values."""
    keys = []
    pattern = pattern_hex.upper()
    
    if family_code is not None:
        print("Error: Pattern generation is not supported for Dallas protocols (DS1990A/DS1420) due to required CRC calculation. Please use 'sequential' or 'random' mode.")
        return []
        
    if len(pattern) != length_bytes * 2:
        print(f"Error: Pattern '{pattern_hex}' must be {length_bytes * 2} hex characters long.")
        return []

    x_count = pattern.count("X")
    
    if x_count == 0:
        print(f"Warning: Pattern '{pattern_hex}' contains no 'X' characters for variation. Generating {count} copies of the pattern.")
        for _ in range(count):
            keys.append(pattern)
        return keys

    # Calculate the number of variations to generate
    max_variations = 16**x_count
    if count > max_variations:
        print(f"Warning: Requested count ({count}) is greater than maximum possible variations ({max_variations}). Generating all {max_variations} variations.")
        count = max_variations
        
    # Limit to 100,000 keys to prevent excessive runtime/file size
    if count > 100000:
        print(f"Warning: Limiting generation count to 100,000 keys to prevent excessive runtime/file size.")
        count = 100000
        
    # Generate keys
    for i in range(count):
        # Determine the value to substitute for 'X'
        # The substitution value must be padded to the length of x_count
        sub_value = f"{i:0{x_count}X}"
        
        # Replace 'X's in the pattern
        current_key = pattern
        
        # Replace each 'X' with the corresponding character from sub_value
        # This is simpler and more robust than the character-by-character loop
        for char_to_replace in sub_value:
            current_key = current_key.replace('X', char_to_replace, 1)
            
        keys.append(current_key)
        
    return keys

# --- Interactive Logic ---

def get_user_input(prompt, validator=None, default=None):
    """Helper function to get and validate user input."""
    while True:
        try:
            if default is not None:
                user_input = input(f"{prompt} [{default}]: ")
                if not user_input:
                    return default
            else:
                user_input = input(f"{prompt}: ")
            
            if validator:
                validated_input = validator(user_input)
                return validated_input
            return user_input
        except ValueError as e:
            print(f"Invalid input: {e}")
        except KeyboardInterrupt:
            print("\nOperation cancelled.")
            return None

def validate_protocol(protocol_name):
    """Validates the protocol name."""
    protocol_name = protocol_name.upper()
    if protocol_name not in PROTOCOLS:
        raise ValueError(f"Protocol must be one of: {', '.join(PROTOCOLS.keys())}")
    return protocol_name

def validate_mode(mode_name):
    """Validates the generation mode."""
    mode_name = mode_name.lower()
    if mode_name not in ["sequential", "random", "pattern"]:
        raise ValueError("Mode must be 'sequential', 'random', or 'pattern'")
    return mode_name

def validate_count(count_str):
    """Validates the key count."""
    count = int(count_str)
    if count <= 0:
        raise ValueError("Count must be a positive integer.")
    if count > 1000000:
        print("Warning: Large count requested. Limiting to 1,000,000 keys.")
        return 1000000
    return count

def run_generator():
    """Prompts user for parameters and runs the key generation."""
    print("\nSelect the Protocol to generate keys:")
    
    protocol_keys = list(PROTOCOLS.keys())
    protocol_map = {}
    
    for i, key in enumerate(protocol_keys):
        info = PROTOCOLS[key]
        hex_chars = info[0] * 2
        bytes_count = info[0]
        description = info[2]
        
        # Format: 1. DS1990A (Dallas DS1990A (16 hex chars, 8 bytes))
        display_text = f"{i+1}. {key} ({description.split('(')[0].strip()} ({hex_chars} hex chars, {bytes_count} bytes))"
        print(display_text)
        protocol_map[str(i+1)] = key
        
    print("0. Back")
    
    while True:
        choice = input(f"Enter your choice (0-{len(protocol_keys)}): ").strip()
        if choice == '0':
            return
        if choice in protocol_map:
            protocol = protocol_map[choice]
            break
        print("Invalid choice.")

    protocol_info = PROTOCOLS[protocol]
    length_bytes = protocol_info[0]
    family_code = protocol_info[1]
    
    # --- Mode Selection ---
    print("\nSelect the Generation Mode:")
    print("1. Sequential (Incremental)")
    print("2. Random")
    print("3. Pattern (Cyfral/Metakom only)")
    print("0. Back")
    
    mode_map = {"1": "sequential", "2": "random", "3": "pattern"}
    
    while True:
        choice = input("Enter your choice (0-3): ").strip()
        if choice == '0':
            return
        if choice in mode_map:
            mode = mode_map[choice]
            break
        print("Invalid choice.")
        
    # --- Parameter Input ---
    start_hex = "0"
    pattern_hex = ""
    
    if mode == "sequential":
        if family_code is not None:
            # Dallas: 6-byte serial (12 hex chars)
            start_prompt = "Enter starting serial number (12 hex chars max)"
        else:
            # Cyfral/Metakom: 4-byte key (8 hex chars)
            start_prompt = "Enter starting key (8 hex chars max)"
        
        start_hex = get_user_input(start_prompt, default="0")
        if start_hex is None: return
        
    elif mode == "pattern":
        if family_code is not None:
            print("Error: Pattern mode is disabled for Dallas protocols. Please choose 'sequential' or 'random'.")
            return
        
        pattern_prompt = f"Enter pattern ({length_bytes*2} hex chars, use 'X' for sequential variation)"
        pattern_hex = get_user_input(pattern_prompt)
        if pattern_hex is None: return
        
    # 3. Count
    count_raw = get_user_input("Enter number of keys to generate", validate_count, default="1000")
    if count_raw is None: return
    count = int(count_raw)
        
    # --- Generation ---
    print(f"\nGenerating {count} keys for {protocol} in '{mode}' mode...")
    start_time = time.time()
    
    keys = []
    if mode == "sequential":
        keys = generate_sequential_keys(start_hex, count, length_bytes, family_code)
    elif mode == "random":
        # Random generation for Dallas is handled inside the loop to ensure correct CRC for each key
        if family_code is not None:
            for _ in range(count):
                # Generate 6 random bytes for the serial number (12 hex chars)
                serial_hex = generate_random_key(6)
                keys.append(generate_dallas_key(family_code, serial_hex))
        else:
            # Random generation for Cyfral/Metakom is on the whole 4-byte key.
            for _ in range(count):
                keys.append(generate_random_key(length_bytes))
    elif mode == "pattern":
        keys = generate_pattern_keys(pattern_hex, count, length_bytes, family_code)

    end_time = time.time()
    
    if not keys:
        print("No keys generated. Please check your input parameters.")
        return

    # --- Output ---
    default_filename = f"{protocol}_{mode}_{len(keys)}.txt"
    output_filename = get_user_input(f"Enter output file name", default=default_filename)
    if output_filename is None: return
        
    try:
        with open(output_filename, "w") as f:
            for key in keys:
                f.write(key + "\n")
        
        print(f"\n[SUCCESS] Successfully generated {len(keys)} keys in {output_filename}")
        print(f"Time taken: {end_time - start_time:.2f} seconds")
        print(f"File saved to: {os.path.abspath(output_filename)}")
        
    except Exception as e:
        print(f"[ERROR] Error writing to file: {e}")


def main_menu():
    """The main interactive loop for the Ibutton Generator."""
    print("--- iButton Key Generator ---")
    
    while True:
        print("\nSelect an option:")
        print("1. Generate iButton Keys")
        print("0. Exit")
        
        choice = input("Enter your choice (0-1): ").strip()
        
        if choice == '1':
            run_generator()
        elif choice == '0':
            print("Exiting Generator. Goodbye!")
            break
        else:
            print("Invalid choice. Please enter '1' or '0'.")

if __name__ == "__main__":
    main_menu()
