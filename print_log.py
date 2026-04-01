import sys
try:
    with open('test_unijui.log', 'r', encoding='utf-8') as f:
        print(f.read())
except Exception as e:
    print(f"Error reading log: {e}")
