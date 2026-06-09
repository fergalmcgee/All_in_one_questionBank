import json
import re

# User's Proposed Schema
PROPOSED_SCHEMA = {
    "Data Representation": ["Number systems", "Text, sound, and images", "Data storage and compression"],
    "Data Transmission": ["Types and methods", "Error detection", "Encryption"],
    "Hardware": ["Computer architecture", "Input and output devices", "Data storage", "Network hardware"],
    "Software": ["Types of software and interrupts", "Programming languages, translators, and IDEs"],
    "Internet and Uses": ["Internet vs. World Wide Web", "Digital currency", "Cybersecurity"],
    "Automated and Emerging Technologies": ["Automated systems", "Robotics", "Artificial intelligence"],
    "Algorithms, Programming, and Logic": ["Algorithm design, problem-solving, and program lifecycle", "Validation and testing", "Writing algorithms in pseudocode and flowcharts"],
    "Programming Concepts": ["Data types", "Variables and constants", "Input/output", "Selection, iteration, totalling, counting, string handling", "Arithmetic, logical, and Boolean operations", "Procedures and functions", "Maintainable programs"],
    "Arrays and File Handling": ["1D and 2D arrays", "File operations"],
    "Databases": ["Basic database design", "SQL operations"],
    "Boolean Logic": ["Logic gates", "Truth tables", "Writing and interpreting logic expressions"]
}

# Mapping Current Topics to Proposed Topics
TOPIC_MAPPING = {
    "Data Representation": "Data Representation",
    "Data Transmission": "Data Transmission",
    "Hardware": "Hardware",
    "Software": "Software",
    "The Internet": "Internet and Uses",
    "Cyber Security": "Internet and Uses", # Merged
    "Robotics": "Automated and Emerging Technologies",
    "Artificial Inteligence": "Automated and Emerging Technologies",
    "Automation": "Automated and Emerging Technologies",
    "Expert Systems": "Automated and Emerging Technologies", # Assumed
    "Algorithms & Errors": "Algorithms, Programming, and Logic",
    "Lifcycle": "Algorithms, Programming, and Logic",
    "Valid & Verification": "Algorithms, Programming, and Logic",
    "Trace Tables": "Algorithms, Programming, and Logic", # Assumed
    "Programming Concepts": "Programming Concepts",
    "File Handeling": "Arrays and File Handling",
    "Databases": "Databases",
    "Boolean Logic": "Boolean Logic",
    "Big Programming Question": "Programming Concepts" # Assumed, or maybe Arrays/File Handling?
}

def check_keywords(text, keywords):
    text = text.lower()
    for k in keywords:
        if k.lower() in text:
            return True
    return False

def validate_schema(file_path):
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error loading JSON: {e}")
        return

    current_topics = data.get('topics', {})

    print("--- Schema Validation Report ---\n")

    # 1. Structural Changes
    print("### Structural Changes Required")
    for curr, proposed in TOPIC_MAPPING.items():
        if curr not in current_topics:
            continue
        if curr != proposed:
            print(f"- Move/Merge '{curr}' -> '{proposed}'")
    print("")

    # 2. Content Validation
    print("### Content Validation (Sample Mismatches)")

    for curr_topic, groups in current_topics.items():
        proposed_topic = TOPIC_MAPPING.get(curr_topic, "UNKNOWN")

        if proposed_topic == "UNKNOWN":
            print(f"[WARNING] Current topic '{curr_topic}' has no mapping in proposed schema.")
            continue

        subtopics = PROPOSED_SCHEMA.get(proposed_topic, [])

        # Create a keyword list from subtopics for basic checking
        # This is a heuristic.
        topic_keywords = []
        for st in subtopics:
            topic_keywords.extend(st.replace(" and ", " ").replace(",", "").split())

        # Filter out common words
        topic_keywords = [w for w in topic_keywords if len(w) > 3]

        for group in groups:
            group_id = group.get('group_id', 'N/A')
            questions = group.get('questions', [])
            tags = group.get('tags', [])

            # Check if tags match any subtopic
            # This is hard because tags might be "Part A" etc.
            # But we can check if the *content* seems to fit the proposed topic description

            # For "Internet and Uses", check if Cyber Security questions fit "Cybersecurity" subtopic
            if proposed_topic == "Internet and Uses" and curr_topic == "Cyber Security":
                # These should fit "Cybersecurity" subtopic
                pass

            # For "Automated...", check if Robotics fits
            if proposed_topic == "Automated and Emerging Technologies" and curr_topic == "Robotics":
                pass

            # General Keyword Check
            # Combine all question text
            full_text = " ".join([q.get('question_text', '') for q in questions])
            full_text += " ".join(tags)

            # If we are in "Arrays and File Handling", check for "array", "file", "read", "write"
            if proposed_topic == "Arrays and File Handling":
                if not check_keywords(full_text, ["array", "file", "read", "write", "open", "close"]):
                    print(f"- [POTENTIAL MISMATCH] Group '{group_id}' (currently in '{curr_topic}') might not fit '{proposed_topic}'. Text sample: {full_text[:50]}...")

            # If we are in "Data Transmission", check for "serial", "parallel", "duplex", "error", "encryption"
            if proposed_topic == "Data Transmission":
                 if not check_keywords(full_text, ["serial", "parallel", "duplex", "simplex", "error", "parity", "checksum", "check digit", "arq", "encryption", "cipher"]):
                     # It might be "Types and methods" which is broad, but let's see
                     pass

            # Check for "Big Programming Question" content
            if curr_topic == "Big Programming Question":
                 print(f"- [REVIEW] Group '{group_id}' in 'Big Programming Question' mapped to '{proposed_topic}'. Verify content.")

if __name__ == "__main__":
    validate_schema('/Users/fergal.mcgee/Documents/python/QuestionBankTest/CSIG/IGTheory.json')
