from __future__ import annotations

import sys

from marshmallow import Schema, fields


class CanarySchema(Schema):
    times = fields.List(fields.DateTime())
    pair = fields.Tuple((fields.DateTime(),))

    class Meta:
        datetimeformat = "iso8601"


def main() -> int:
    try:
        schema = CanarySchema()
    except AttributeError as error:
        expected = {
            "'List' object has no attribute 'opts'",
            "'Tuple' object has no attribute 'opts'",
        }
        if str(error) not in expected:
            print(f"unexpected AttributeError: {error}", file=sys.stderr)
            return 24
        print(f"pre-fix failure reproduced: {error}")
        return 23

    if schema.fields["times"].inner.format != "iso8601":
        print("List inner DateTime did not inherit iso8601", file=sys.stderr)
        return 25
    if schema.fields["pair"].tuple_fields[0].format != "iso8601":
        print("Tuple inner DateTime did not inherit iso8601", file=sys.stderr)
        return 26
    print("post-fix behavior verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
