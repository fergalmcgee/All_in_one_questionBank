import json
import collections

# New Schema Keys (Ordered as per user request)
NEW_SCHEMA_KEYS = [
    "Data Representation",
    "Data Transmission",
    "Hardware",
    "Software",
    "Internet and Uses",
    "Automated and Emerging Technologies",
    "Algorithms, Programming, and Logic",
    "Programming Concepts",
    "Arrays and File Handling",
    "Databases",
    "Boolean Logic"
]

# Mapping: Old Topic -> New Topic
TOPIC_MAPPING = {
    "Data Representation": "Data Representation",
    "Data Transmission": "Data Transmission",
    "Hardware": "Hardware",
    "Software": "Software",
    "The Internet": "Internet and Uses",
    "Cyber Security": "Internet and Uses",
    "Robotics": "Automated and Emerging Technologies",
    "Artificial Inteligence": "Automated and Emerging Technologies", # Typo in original
    "Automation": "Automated and Emerging Technologies",
    "Expert Systems": "Automated and Emerging Technologies",
    "Algorithms & Errors": "Algorithms, Programming, and Logic",
    "Lifcycle": "Algorithms, Programming, and Logic", # Typo in original
    "Valid & Verification": "Algorithms, Programming, and Logic", # Typo in original
    "Trace Tables": "Algorithms, Programming, and Logic",
    "Programming Concepts": "Programming Concepts",
    "File Handeling": "Arrays and File Handling", # Typo in original
    "Databases": "Databases",
    "Boolean Logic": "Boolean Logic",
    "Big Programming Question": "Arrays and File Handling" # Decision made
}

def restructure_json(file_path):
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error loading JSON: {e}")
        return

    old_topics = data.get('topics', {})
    new_topics = collections.defaultdict(list)

    # Initialize new topics with empty lists to preserve order
    for key in NEW_SCHEMA_KEYS:
        new_topics[key] = []

    print("--- Restructuring Report ---")

    for old_key, groups in old_topics.items():
        if old_key not in TOPIC_MAPPING:
            print(f"[WARNING] Topic '{old_key}' has no mapping. Keeping it as is (or dropping if not intended).")
            # If it's not in mapping, maybe we should keep it?
            # But the user wants the specific schema.
            # Let's check if we missed anything.
            # The script `analyze_theory.py` listed all topics.
            # My mapping covers all of them.
            continue

        new_key = TOPIC_MAPPING[old_key]
        print(f"Moving {len(groups)} groups from '{old_key}' to '{new_key}'")
        new_topics[new_key].extend(groups)

    # Replace topics in data
    data['topics'] = dict(new_topics)

    # Write back
    try:
        with open(file_path, 'w') as f:
            json.dump(data, f, indent=2)
        print("\nSuccessfully saved restructured JSON.")
    except Exception as e:
        print(f"Error saving JSON: {e}")

if __name__ == "__main__":
    restructure_json('/Users/fergal.mcgee/Documents/python/QuestionBankTest/CSIG/IGTheory.json')
