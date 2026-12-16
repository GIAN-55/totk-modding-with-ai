import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.address.Address;
import ghidra.program.model.listing.Function;
import java.io.FileWriter;
import java.io.PrintWriter;

/**
 * Decompile functions containing the supplied addresses.
 * Usage: DecompileList.java <output.txt> <addr1> [addr2 ...]
 * Addresses accept Java numeric syntax, for example 0x123456.
 */
public class DecompileList extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 2) {
            printerr("Usage: DecompileList.java <output.txt> <addr1> [addr2 ...]");
            return;
        }
        DecompInterface decomp = new DecompInterface();
        decomp.openProgram(currentProgram);
        try (PrintWriter out = new PrintWriter(new FileWriter(args[0]))) {
            for (int i = 1; i < args.length; i++) {
                String text = args[i];
                Address addr = toAddr(Long.decode(text));
                Function fn = getFunctionContaining(addr);
                if (fn == null) {
                    try {
                        disassemble(addr);
                        fn = createFunction(addr, null);
                    } catch (Exception e) {
                        out.println("createFunction error at " + text + ": " + e);
                    }
                }
                out.println("======== FUNC @ " + text + " entry=" + (fn == null ? "?" : fn.getEntryPoint()));
                if (fn == null) {
                    out.println("NO FUNCTION");
                    continue;
                }
                DecompileResults res = decomp.decompileFunction(fn, 120, monitor);
                out.println(res.decompileCompleted() ? res.getDecompiledFunction().getC() : "DECOMPILE FAILED");
            }
        }
    }
}
