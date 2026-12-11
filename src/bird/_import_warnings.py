# Pydantic before 2.7 words this warning without the model name, so the pattern
# allows both forms.
SCHEMA_SHADOW_WARNING = r'Field name "schema" .*shadows an attribute in parent "BaseModel"'
