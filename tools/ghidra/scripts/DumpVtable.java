import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import java.io.FileWriter;
import java.io.PrintWriter;

/**
 * Dump the first 24 slots of one or more vtables.
 * Usage: DumpVtable.java <output.txt> <addr1> [addr2 ...]
 */
public class DumpVtable extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 2) {
            printerr("Usage: DumpVtable.java <output.txt> <addr1> [addr2 ...]");
            return;
        }
        try (PrintWriter out = new PrintWriter(new FileWriter(args[0]))) {
            for (int a = 1; a < args.length; a++) {
                Address base = toAddr(Long.decode(args[a]));
                out.println("==== VTABLE @ " + args[a]);
                for (int i = 0; i < 24; i++) {
                    Address slot = base.add(i * 8);
                    long val = getLong(slot);
                    Address target = toAddr(val);
                    Function fn = getFunctionContaining(target);
                    out.println(String.format("+%02x -> 0x%x  %s", i * 8, val, fn == null ? "(no fn)" : fn.getName()));
                }
            }
        }
    }
}
