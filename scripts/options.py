"""Stable recipe options shared by the CLI, the exporter and validation."""
ITEMS=('cap','backpack','purse','bag','phone','watch','jewelry')
LEVELS=('auto','high','medium','low')
def level(recipe,limit):
    value=recipe['detail']
    return value if value!='auto' else ('high' if limit>=100000 else 'medium' if limit>=30000 else 'low')

def selected(recipe):
    return [item for item in ITEMS if recipe[item]]
