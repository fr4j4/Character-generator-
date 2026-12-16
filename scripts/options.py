"""Stable recipe options shared by the CLI, the exporter and validation."""
ITEMS=('cap','backpack','purse','bag','phone','watch','jewelry')
LEVELS=('auto','high','medium','low')
def level(recipe,limit):
    value=recipe['detail']
    return value if value!='auto' else ('high' if limit>=100000 else 'medium' if limit>=30000 else 'low')

def selected(recipe):
    return [item for item in ITEMS if recipe[item]]

# Shape choices are independent of the three existing fabric colours.
GARMENTS = {
    'top': ('tee', 'shirt', 'turtleneck', 'hoodie'),
    'bottom': ('chinos', 'jeans', 'cargo', 'shorts', 'skirt', 'pleated'),
    'outer': ('overshirt', 'none', 'bomber', 'coat'),
}
# Store resolved garments, never a second preset that could override --base.
def outfit(top, bottom, outer, tee, pants, shirt):
    return dict(top=top, bottom=bottom, outer=outer, tee=tee, pants=pants, shirt=shirt)

OUTFITS = {
    'classic': outfit('tee', 'chinos', 'overshirt', 'eddfc6','966042','245051'),
    'casual': outfit('tee', 'jeans', 'none', 'bc4934','304c69','32475a'),
    'office': outfit('shirt', 'chinos', 'none', 'b8d6de','3b414e','274356'),
    'summer': outfit('tee', 'shorts', 'none', '247574','d6b47f','355760'),
    'street': outfit('hoodie', 'cargo', 'none', 'd19a3e','484f40','293842'),
    'college': outfit('shirt', 'pleated', 'none', 'f3e9d6','80364a','52433c'),
    'knit': outfit('turtleneck', 'skirt', 'none', '33484c','b06342','392e32'),
    'sport': outfit('tee', 'cargo', 'bomber', 'f1e6cf','313840','853642'),
    'winter': outfit('turtleneck', 'jeans', 'coat', '2d3743','344459','b17c51'),
    'city': outfit('shirt', 'skirt', 'coat', 'e6d7be','284b48','25354b'),
}

SKIRTS = ('skirt', 'pleated')


def tucked(r):
    return (r['bottom'] in SKIRTS and r['top']!='hoodie' or
            r['bottom']=='chinos' and r['top']=='shirt')


def compact_pleats(recipe, limit):
    """Use a fixed 16-pleat mesh at small budgets, including the 30k tier."""
    return recipe['bottom']=='pleated' and limit<32000
