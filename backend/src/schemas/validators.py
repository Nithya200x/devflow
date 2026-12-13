"""Request validation schemas for high-risk endpoints.

Used by: auth (login/register), deployments (create), orchestration (event
ingest) and alertmanager (silence create). Kept intentionally small - only
endpoints where malformed input can cause real damage are validated here.
"""
from marshmallow import INCLUDE, Schema, fields, validate, ValidationError


class LoginSchema(Schema):
    class Meta:
        unknown = INCLUDE

    username = fields.String(required=True, validate=validate.Length(min=1, max=150))
    password = fields.String(required=True, validate=validate.Length(min=1, max=256))


class RegisterSchema(Schema):
    class Meta:
        unknown = INCLUDE

    name = fields.String(required=True, validate=validate.Length(min=1, max=150))
    email = fields.Email(required=True)
    username = fields.String(required=True, validate=validate.Length(min=3, max=150))
    password = fields.String(required=True, validate=validate.Length(min=8, max=256))


class DeploymentCreateSchema(Schema):
    class Meta:
        unknown = INCLUDE

    project_id = fields.Integer(required=True)
    branch = fields.String(load_default="main", validate=validate.Length(max=255))
    commit_sha = fields.String(load_default="", validate=validate.Length(max=64))
    environment = fields.String(load_default="dev", validate=validate.Length(max=50))


class OrchestrationEventSchema(Schema):
    class Meta:
        unknown = INCLUDE

    event_type = fields.String(required=True, validate=validate.Length(min=1, max=100))
    project_id = fields.Integer(allow_none=True, load_default=None)
    repository_owner = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=255))
    repository_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=255))
    metadata = fields.Dict(load_default=dict)


class SilenceMatcherSchema(Schema):
    class Meta:
        unknown = INCLUDE

    name = fields.String(required=True, validate=validate.Length(min=1, max=255))
    value = fields.String(load_default="", validate=validate.Length(max=1024))
    isRegex = fields.Boolean(load_default=False)
    isEqual = fields.Boolean(load_default=True)


class SilenceCreateSchema(Schema):
    class Meta:
        unknown = INCLUDE

    matchers = fields.List(
        fields.Nested(SilenceMatcherSchema),
        required=True,
        validate=validate.Length(min=1),
    )
    duration = fields.String(load_default="1h", validate=validate.Length(max=20))
    comment = fields.String(load_default="", validate=validate.Length(max=500))
    created_by = fields.String(load_default="devflow", validate=validate.Length(max=150))


class NotificationProviderUpdateSchema(Schema):
    class Meta:
        unknown = INCLUDE

    enabled = fields.Boolean(required=False)
    min_severity = fields.String(
        required=False,
        validate=validate.OneOf(["low", "medium", "high", "critical"]),
    )
    config = fields.Dict(required=False)


class NotificationTestSchema(Schema):
    class Meta:
        unknown = INCLUDE

    provider_name = fields.String(allow_none=True, load_default=None, validate=validate.Length(max=50))
    recipient = fields.String(load_default="", validate=validate.Length(max=512))


def load_or_errors(schema, data):
    """Validate `data` against `schema`.

    Returns (cleaned_data, None) on success or (None, errors_dict) on failure.
    """
    try:
        return schema.load(data if data is not None else {}), None
    except ValidationError as err:
        return None, err.messages
