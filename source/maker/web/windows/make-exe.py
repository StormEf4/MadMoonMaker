#!/usr/bin/env python3
"""
MadMoonMaker.exe, the maker as a Windows app (maker/README.md, "The Windows app"): MadMoonMaker.cs built by a C# compiler
(Mono's mcs, `apt-get install mono-mcs`, or Windows' own csc.exe), with the whole site in it, so that the one file is all
there is to it.

It's compiled against Microsoft's own list of what .NET Framework 4.5 has (its reference assemblies, a package of
NuGet's, fetched at a pinned version, checked and kept in maker/web/.cache/), never the compiler's own libraries: Mono's
have methods that Windows' haven't, and a call to one stops the app as it opens.

    python3 maker/web/windows/make-exe.py --site maker/web/dist-site --out MadMoonMaker.exe
    python3 maker/web/windows/make-exe.py --out MadMoonMaker.exe        (none in it: it opens the site beside it)

The site is make-site.py's folder. Nothing from a ROM is in it, so nothing is in this.
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
WINDOWS_OWN = Path(os.environ.get("WINDIR", "C:/Windows")) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
PARTS = ("mscorlib", "System", "System.Core", "System.Drawing", "System.Windows.Forms", "System.IO.Compression")
CACHE = HERE.parent / ".cache"
FRAMEWORK, VERSION = "microsoft.netframework.referenceassemblies.net45", "1.0.3"
SHA256 = "23a9f94ea3e2cb88cd8341af75b811c6fb5cb82516fc696e95ed4620279128e3"


def framework(to):
    """What Windows' .NET Framework has, for the compiler: its assemblies' lists of names, in a folder"""
    name = f"{FRAMEWORK}.{VERSION}.nupkg"
    kept = CACHE / name
    if not kept.exists() or hashlib.sha256(kept.read_bytes()).hexdigest() != SHA256:
        with urllib.request.urlopen(f"https://api.nuget.org/v3-flatcontainer/{FRAMEWORK}/{VERSION}/{name}") as r:
            data = r.read()
        if hashlib.sha256(data).hexdigest() != SHA256:
            sys.exit(f"make-exe: {name} isn't what it was: its hash is another")
        CACHE.mkdir(exist_ok=True)
        kept.write_bytes(data)
    with zipfile.ZipFile(kept) as z:
        for part in PARTS:
            (to / f"{part}.dll").write_bytes(z.read(f"build/.NETFramework/v4.5/{part}.dll"))
    return [f"-r:{to / part}.dll" for part in PARTS]


def packed(site, out):
    """The site as one zip, its files in order and all of one day, so that the same site is the same bytes: its hash"""
    files = sorted(p for p in site.rglob("*") if p.is_file())
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in files:
            z.writestr(zipfile.ZipInfo(p.relative_to(site).as_posix(), (1980, 1, 1, 0, 0, 0)), p.read_bytes(),
                       zipfile.ZIP_DEFLATED, 9)
    return hashlib.sha1(out.read_bytes()).hexdigest()[:12]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--site", type=Path, help="the site to put in it (make-site.py's folder)")
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    compiler = shutil.which("mcs") or (str(WINDOWS_OWN) if WINDOWS_OWN.exists() else None)
    if compiler is None:
        sys.exit("make-exe: no C# compiler here (apt-get install mono-mcs)")
    if args.site and not (args.site / "editor/index.html").exists():
        sys.exit(f"make-exe: {args.site} isn't the site (make-site.py writes it)")
    version = json.loads((HERE.parent / "version.json").read_text())["version"]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "Version.cs").write_text(f'[assembly: System.Reflection.AssemblyVersion("{version}.0")]\n')
        command = [compiler, "-nologo", "-optimize+", "-target:winexe", "-platform:anycpu", "-nostdlib", "-noconfig",
                   f"-out:{tmp / 'app.exe'}", f"-win32icon:{HERE / 'icon.ico'}", *framework(tmp)]
        if args.site:
            (tmp / "build.txt").write_text(packed(args.site, tmp / "site.zip"))
            command += [f"-resource:{tmp / name},{name}" for name in ("site.zip", "build.txt")]
        subprocess.run([*command, str(HERE / "MadMoonMaker.cs"), str(tmp / "Version.cs")], check=True)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(tmp / "app.exe", args.out)
    print(f"{args.out}: {args.out.stat().st_size:,} bytes, {'the site in it' if args.site else 'for the site beside it'}")


if __name__ == "__main__":
    main()
