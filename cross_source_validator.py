"""Conservative cross-source identity validation."""
from semantic_mapper import norm

def identity_key(row):
    number=norm(row.get('material_no'))
    name=norm(row.get('material_name'))
    return ('NO',number) if number else (('NAME',name) if name else None)

def validate_pair(a,b):
    na,nb=norm(a.get('material_no')),norm(b.get('material_no'))
    ma,mb=norm(a.get('material_name')),norm(b.get('material_name'))
    if na and nb and na!=nb: return 'CONFLICT_MATERIAL_NO'
    if ma and mb and ma!=mb: return 'REVIEW_NAME_CONFLICT'
    if na and nb and na==nb: return 'MATCH_NUMBER'
    # Name-only matching is not a reliable automatic join.
    return 'REVIEW_IDENTITY'
