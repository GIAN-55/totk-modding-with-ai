# McSharp — C# .mc experiment — DO NOT USE (status: uncertain/risky)

C# reimplementation of the .mc codec with a RepackTool. Status: output never
validated in-game; in earlier sessions it produced dubious files and one
attempt hung Eden. Moreover: even if it worked, the game's real compression
format (MeshCodec proper) has no correct public encoder — McSharp does not
verifiably solve it either.

**Do not use for anything in production.** Kept only as a format reference.
To READ .mc: MeshCodec. To WRITE: no solution exists — design mods so they
don't need it.
