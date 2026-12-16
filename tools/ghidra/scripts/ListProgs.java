import ghidra.app.script.GhidraScript;

/** Print the current program name, useful as a headless smoke test. */
public class ListProgs extends GhidraScript {
    public void run() throws Exception {
        println("prog=" + currentProgram.getName());
    }
}
