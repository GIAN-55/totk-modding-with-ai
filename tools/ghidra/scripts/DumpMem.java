import ghidra.app.script.GhidraScript;
import ghidra.program.model.mem.MemoryBlock;
import java.io.FileWriter;
import java.io.PrintWriter;

/**
 * Dump memory block names, starts and sizes.
 * Usage: DumpMem.java <output.txt>
 */
public class DumpMem extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 1) {
            printerr("Usage: DumpMem.java <output.txt>");
            return;
        }
        try (PrintWriter out = new PrintWriter(new FileWriter(args[0]))) {
            for (MemoryBlock block : currentProgram.getMemory().getBlocks()) {
                out.println(block.getName() + " start=" + block.getStart() + " size=0x" + Long.toHexString(block.getSize()));
            }
        }
    }
}
