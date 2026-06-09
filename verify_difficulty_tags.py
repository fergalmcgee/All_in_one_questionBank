import json
import collections

DIFFICULTIES = ["Easy", "Medium", "Hard"]

def get_dominant_difficulty(questions):
    counts = collections.Counter()
    for q in questions:
        diff = q.get('difficulty', '').capitalize()
        if diff in DIFFICULTIES:
            counts[diff] += 1

    if not counts:
        return None

    # Simple logic: return the most common one.
    # Tie-breaking: Hard > Medium > Easy? Or just first?
    # Let's use max.
    return counts.most_common(1)[0][0]

def verify_and_fix_tags(file_path):
    try:
        with open(file_path, 'r') as f:
            data = json.load(f)
    except Exception as e:
        print(f"Error loading JSON: {e}")
        return

    topics = data.get('topics', {})
    updates = 0

    print("--- Difficulty Tag Verification Report ---")

    for topic_name, groups in topics.items():
        for group in groups:
            group_id = group.get('group_id', 'N/A')
            questions = group.get('questions', [])
            tags = group.get('tags', [])

            # 1. Determine calculated difficulty
            calc_diff = get_dominant_difficulty(questions)

            # 2. Check if difficulty tag exists
            existing_diff_tag = None
            for t in tags:
                if t.capitalize() in DIFFICULTIES:
                    existing_diff_tag = t.capitalize()
                    break

            # 3. Logic to fix/add
            if calc_diff:
                if not existing_diff_tag:
                    print(f"Group '{group_id}': Missing difficulty tag. Calculated: '{calc_diff}'. Adding it.")
                    tags.append(calc_diff)
                    group['tags'] = tags
                    updates += 1
                elif existing_diff_tag != calc_diff:
                    # Mismatch
                    # If the group is mostly Easy but tagged Medium, should we change it?
                    # User asked to "verify... correct tag".
                    # Let's trust the questions' individual difficulty fields as the source of truth.
                    print(f"Group '{group_id}': Tag mismatch. Found '{existing_diff_tag}', Calculated '{calc_diff}'. Updating.")
                    # Remove old, add new
                    tags = [t for t in tags if t.capitalize() not in DIFFICULTIES]
                    tags.append(calc_diff)
                    group['tags'] = tags
                    updates += 1
            else:
                print(f"Group '{group_id}': No valid difficulty fields in questions.")

    if updates > 0:
        print(f"\nUpdated difficulty tags for {updates} groups.")
        try:
            with open(file_path, 'w') as f:
                json.dump(data, f, indent=2)
            print("Successfully saved JSON.")
        except Exception as e:
            print(f"Error saving JSON: {e}")
    else:
        print("\nNo updates needed. All difficulty tags appear correct.")

if __name__ == "__main__":
    verify_and_fix_tags('/Users/fergal.mcgee/Documents/python/QuestionBankTest/CSIG/IGTheory.json')
