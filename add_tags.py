import json

# Keyword to Tag Mapping
KEYWORD_TAGS = {
    "trace table": "Trace Tables",
    "dry run": "Trace Tables",
    "robot": "Robotics",
    "artificial intelligence": "Artificial Intelligence",
    "expert system": "Expert Systems",
    "knowledge base": "Expert Systems",
    "inference engine": "Expert Systems",
    "sensor": "Automated Systems", # Be careful, sensors are in many things
    "microprocessor": "Automated Systems",
    "encryption": "Encryption",
    "cipher": "Encryption",
    "malware": "Cybersecurity",
    "virus": "Cybersecurity",
    "hacker": "Cybersecurity",
    "phishing": "Cybersecurity",
    "spyware": "Cybersecurity",
    "logic gate": "Logic Gates",
    "truth table": "Truth Tables",
    "lifecycle": "Program Lifecycle",
    "analysis": "Program Lifecycle", # Context dependent, but usually safe in CS
    "design": "Program Lifecycle",
    "testing": "Program Lifecycle",
    "validation": "Validation and Verification",
    "verification": "Validation and Verification"
}

# Specific Topic Constraints (Optional, to avoid false positives)
# e.g. Only tag "Robotics" if in "Automated and Emerging Technologies"
TOPIC_CONSTRAINTS = {
    "Robotics": "Automated and Emerging Technologies",
    "Artificial Intelligence": "Automated and Emerging Technologies",
    "Expert Systems": "Automated and Emerging Technologies",
    "Automated Systems": "Automated and Emerging Technologies",
    "Trace Tables": "Algorithms, Programming, and Logic",
    "Program Lifecycle": "Algorithms, Programming, and Logic",
    "Validation and Verification": "Algorithms, Programming, and Logic",
    "Encryption": ["Data Transmission", "Internet and Uses"], # Can be in both
    "Cybersecurity": "Internet and Uses",
    "Logic Gates": "Boolean Logic",
    "Truth Tables": "Boolean Logic"
}

def add_tags(file_path):
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error loading JSON: {e}")
        return

    topics = data.get('topics', {})
    count_updates = 0

    print("--- Tagging Report ---")

    for topic_name, groups in topics.items():
        for group in groups:
            group_id = group.get('group_id', 'N/A')
            questions = group.get('questions', [])
            current_tags = group.get('tags', [])

            # Combine text for analysis
            full_text = " ".join([q.get('question_text', '').lower() for q in questions])
            # Also check existing tags (case insensitive)
            existing_tags_lower = [t.lower() for t in current_tags]

            tags_to_add = set()

            for keyword, tag in KEYWORD_TAGS.items():
                if keyword in full_text:
                    # Check constraints
                    allowed_topics = TOPIC_CONSTRAINTS.get(tag)
                    if allowed_topics:
                        if isinstance(allowed_topics, list):
                            if topic_name not in allowed_topics: continue
                        elif topic_name != allowed_topics:
                            continue

                    # Check if already tagged
                    if tag.lower() not in existing_tags_lower:
                        tags_to_add.add(tag)

            if tags_to_add:
                print(f"Group '{group_id}': Adding tags {list(tags_to_add)}")
                current_tags.extend(list(tags_to_add))
                group['tags'] = current_tags
                count_updates += 1

    print(f"\nUpdated {count_updates} groups.")

    # Write back
    try:
        with open(file_path, 'w') as f:
            json.dump(data, f, indent=2)
        print("Successfully saved tagged JSON.")
    except Exception as e:
        print(f"Error saving JSON: {e}")

if __name__ == "__main__":
    add_tags('/Users/fergal.mcgee/Documents/python/QuestionBankTest/CSIG/IGTheory.json')
