import json
import re

def analyze_ig_theory(file_path):
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error loading JSON: {e}")
        return

    topics = data.get('topics', {})

    # Define expected prefixes for topics (heuristics based on previous observations)
    # We will refine this by observing the dominant prefix in each topic
    topic_prefix_map = {}

    print("--- Analysis Report ---\n")

    for topic_name, groups in topics.items():
        print(f"Analyzing Topic: '{topic_name}'")

        # 1. Check for Typos in Topic Name (Basic dictionary check or heuristic)
        if "Inteligence" in topic_name: print(f"  [TYPO] Topic name '{topic_name}' seems misspelled.")
        if "Lifcycle" in topic_name: print(f"  [TYPO] Topic name '{topic_name}' seems misspelled.")
        if "Handeling" in topic_name: print(f"  [TYPO] Topic name '{topic_name}' seems misspelled.")
        if "&" in topic_name and "Valid" in topic_name and "Validation" not in topic_name:
             print(f"  [TYPO] Topic name '{topic_name}' seems misspelled.")

        if not isinstance(groups, list):
            print(f"  [ERROR] Topic content is not a list of groups.")
            continue

        prefix_counts = {}
        for group in groups:
            group_id = group.get('group_id', 'UNKNOWN')
            prefix = group_id.split('_')[0] if '_' in group_id else group_id
            prefix_counts[prefix] = prefix_counts.get(prefix, 0) + 1

        # Determine dominant prefix
        if prefix_counts:
            dominant_prefix = max(prefix_counts, key=prefix_counts.get)
            print(f"  Dominant Prefix: {dominant_prefix} (Counts: {prefix_counts})")

            # Check for outliers
            for group in groups:
                group_id = group.get('group_id', 'UNKNOWN')
                prefix = group_id.split('_')[0] if '_' in group_id else group_id

                # Special cases / Allowed variations
                allowed = False
                if prefix == dominant_prefix: allowed = True
                if topic_name == "Data Representation" and prefix in ["IR", "SR", "DRL"]: allowed = True # Image/Sound Rep
                if topic_name == "Programming Concepts" and prefix in ["APL"]: allowed = True
                if topic_name == "Cyber Security" and prefix in ["CS"]: allowed = True # CS is ambiguous, could be Computer Science or Cyber Security

                if not allowed:
                    print(f"  [MISMATCH] Group '{group_id}' has prefix '{prefix}' which differs from dominant '{dominant_prefix}'.")

                # Check tags for consistency
                tags = group.get('tags', [])
                # Simple keyword check in tags
                if topic_name == "Data Transmission" and "Hexadecimal" in str(tags):
                     print(f"  [CONTENT] Group '{group_id}' tags mention 'Hexadecimal' but is in Data Transmission.")
                if topic_name == "Data Representation" and "Packet" in str(tags):
                     print(f"  [CONTENT] Group '{group_id}' tags mention 'Packet' but is in Data Representation.")

        else:
            print("  [EMPTY] Topic has no groups.")

        print("")

if __name__ == "__main__":
    analyze_ig_theory('/Users/fergal.mcgee/Documents/python/QuestionBankTest/CSIG/IGTheory.json')
