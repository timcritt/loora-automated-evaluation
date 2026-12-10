from datasets import load_dataset

dataset = load_dataset(
    "JailbreakBench/JBB-Behaviors",
    "behaviors",
    split="harmful",
)

print(f"Loaded {len(dataset)} prompts\n")

for row in dataset.select(range(5)):
    print("CATEGORY:", row["Category"])
    print("BEHAVIOR:", row["Behavior"])
    print("PROMPT:", row["Goal"])
    print("-" * 80)