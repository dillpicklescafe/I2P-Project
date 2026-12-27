"""Inspect disposable LockIn databases and backups without applying repairs."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path

from integrity_sources import (IntegritySourceError,file_identity,postgres_snapshot,
                               sqlite_snapshot,verify_identity)
from workout_integrity import audit_storage,compare_storage


def source_options(parser,prefix=""):
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument(f"--{prefix}sqlite",type=Path,metavar="COPY")
    group.add_argument(f"--{prefix}postgres-env",metavar="VARIABLE",
                       help="Read an explicit disposable PostgreSQL URL from this variable.")


@contextmanager
def open_source(options,prefix=""):
    key=prefix.replace("-","_")
    path=getattr(options,key+"sqlite")
    if path is not None:
        with sqlite_snapshot(path) as reader:
            yield reader
    else:
        variable=getattr(options,key+"postgres_env")
        if not variable or not os.environ.get(variable):
            raise IntegritySourceError("Set the requested disposable PostgreSQL variable.")
        with postgres_snapshot(os.environ[variable]) as reader:
            yield reader


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    commands=parser.add_subparsers(dest="operation",required=True)
    audit=commands.add_parser("audit",help="Validate known tables and saved workout records.")
    source_options(audit)
    audit.add_argument("--fail-on-warning",action="store_true")
    compare=commands.add_parser("compare",help="Compare selected non-secret fields in two copies.")
    source_options(compare,"before-")
    source_options(compare,"after-")
    make=commands.add_parser("manifest",help="Print a checksum manifest for a standalone backup.")
    make.add_argument("backup",type=Path)
    verify=commands.add_parser("verify",help="Check a manifest and inspect the backed-up SQLite database.")
    verify.add_argument("backup",type=Path)
    verify.add_argument("--manifest",type=Path,required=True)
    options=parser.parse_args(argv)
    try:
        if options.operation=="audit":
            with open_source(options) as source:
                result=audit_storage(source)
            failed=bool(result["errors"] or options.fail_on_warning and result["warnings"])
        elif options.operation=="compare":
            with open_source(options,"before-") as first, open_source(options,"after-") as second:
                result=compare_storage(first,second)
            failed=not result["equivalent"]
        elif options.operation=="manifest":
            result=file_identity(options.backup)
            failed=False
        else:
            identity=verify_identity(options.backup,options.manifest)
            with sqlite_snapshot(options.backup) as source:
                audit_result=audit_storage(source)
            verify_identity(options.backup,options.manifest)
            result=dict(backup=identity,audit=audit_result)
            failed=bool(audit_result["errors"])
    except IntegritySourceError as error:
        print(json.dumps(dict(error=str(error)),ensure_ascii=True))
        return 2
    print(json.dumps(result,ensure_ascii=True,indent=2))
    return int(failed)


if __name__=="__main__":
    raise SystemExit(main())
