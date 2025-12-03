from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)

# ---------------- CPU STATE ----------------
cpu = {
    "pc": 0,
    "stage": 0,      # 0=FETCH,1=DECODE,2=EXECUTE
    "ir": None,
    "instructions": [],
    "regs": [0] * 8,
    "mem": [0] * 16,
    "history": [],
    "program_text": ""
}

control = {
    "RegWrite": 0,
    "MemRead": 0,
    "MemWrite": 0,
    "ALUSrc": 0,
    "MemToReg": 0,
    "Jump": 0
}

# ------------- PARSER ----------------
def parse_program(text: str):
    lines = [l.strip() for l in text.splitlines() if l.strip() and not l.strip().startswith("//")]
    insts = []
    for line in lines:
        u = line.upper()
        inst = {"text": line}
        if u.startswith(("ADD", "SUB")):
            parts = u.replace(",", " ").split()
            if len(parts) != 4: continue
            inst["opcode"] = parts[0]
            inst["type"] = "R"
            inst["rd"] = int(parts[1].replace("R","") or 0)
            inst["rs"] = int(parts[2].replace("R","") or 0)
            inst["rt"] = int(parts[3].replace("R","") or 0)

        elif u.startswith(("LOAD", "LW")):
            parts = u.replace(",", " ").split()
            if len(parts) != 3: continue
            inst["opcode"] = "LOAD"
            inst["type"] = "I"
            inst["rt"] = int(parts[1].replace("R","") or 0)
            off, rs = parts[2].split("(")
            inst["offset"] = int(off or 0)
            inst["rs"] = int(rs.replace(")","").replace("R","") or 0)

        elif u.startswith(("STORE", "SW")):
            parts = u.replace(",", " ").split()
            if len(parts) != 3: continue
            inst["opcode"] = "STORE"
            inst["type"] = "I"
            inst["rt"] = int(parts[1].replace("R","") or 0)
            off, rs = parts[2].split("(")
            inst["offset"] = int(off or 0)
            inst["rs"] = int(rs.replace(")","").replace("R","") or 0)

        elif u.startswith(("JUMP", "J ")):
            parts = u.split()
            if len(parts) != 2: continue
            inst["opcode"] = "JUMP"
            inst["type"] = "J"
            inst["target"] = int(parts[1] or 0)

        else:
            continue

        insts.append(inst)

    return insts


# ------------- CPU FUNCTIONS ----------------
def reset_signals():
    for k in control: control[k] = 0

def add_history(msg): cpu["history"].append(msg)

def do_fetch():
    reset_signals()
    if not cpu["instructions"] or not (0 <= cpu["pc"] < len(cpu["instructions"])):
        cpu["ir"] = None
        add_history("FETCH: PC out of range")
        return
    cpu["ir"] = cpu["instructions"][cpu["pc"]]
    add_history(f"FETCH @ PC={cpu['pc']}: {cpu['ir']['text']}")

def do_decode():
    reset_signals()
    inst = cpu["ir"]
    if not inst:
        add_history("DECODE: no instruction")
        return
    op = inst["opcode"]
    if op in ("ADD","SUB"): control["RegWrite"] = 1
    elif op == "LOAD": control.update(RegWrite=1, MemRead=1, ALUSrc=1, MemToReg=1)
    elif op == "STORE": control.update(MemWrite=1, ALUSrc=1)
    elif op == "JUMP": control["Jump"] = 1
    add_history(f"DECODE: {op}")

def do_execute():
    inst = cpu["ir"]
    if not inst:
        add_history("EXECUTE: no instruction")
        return
    op = inst["opcode"]

    if op in ("ADD","SUB"):
        a = cpu["regs"][inst["rs"]]
        b = cpu["regs"][inst["rt"]]
        res = a + b if op == "ADD" else a - b
        if control["RegWrite"]: cpu["regs"][inst["rd"]] = res
        add_history(f"EXECUTE: {op} -> R{inst['rd']} = {res}")
        cpu["pc"] += 1

    elif op == "LOAD":
        base = cpu["regs"][inst["rs"]]
        addr = base + inst["offset"]
        if 0 <= addr < len(cpu["mem"]):
            val = cpu["mem"][addr]
            if control["RegWrite"]: cpu["regs"][inst["rt"]] = val
            add_history(f"EXECUTE: LOAD MEM[{addr}]")
        cpu["pc"] += 1

    elif op == "STORE":
        base = cpu["regs"][inst["rs"]]
        addr = base + inst["offset"]
        val = cpu["regs"][inst["rt"]]
        if 0 <= addr < len(cpu["mem"]):
            cpu["mem"][addr] = val
            add_history(f"EXECUTE: STORE -> MEM[{addr}]")
        cpu["pc"] += 1

    elif op == "JUMP":
        old = cpu["pc"]
        cpu["pc"] = inst["target"]
        add_history(f"EXECUTE: JUMP {old}->{inst['target']}")

    cpu["ir"] = None


def step_once():
    if not cpu["instructions"]:
        add_history("No program loaded.")
        return
    if cpu["stage"] == 0:
        do_fetch()
        cpu["stage"] = 1
    elif cpu["stage"] == 1:
        do_decode()
        cpu["stage"] = 2
    else:
        do_execute()
        cpu["stage"] = 0


def reset_cpu():
    cpu.update(pc=0, stage=0, ir=None, instructions=[],
               regs=[0]*8, mem=[0]*16, history=[], program_text="")
    reset_signals()


# ---------------- ROUTES ----------------
@app.route("/")
def index():
    return render_template("index.html", cpu=cpu, control=control)


@app.route("/load", methods=["POST"])
def load_program():
    text = request.form.get("program", "")
    insts = parse_program(text)
    reset_cpu()
    cpu["program_text"] = text
    if insts:
        cpu["instructions"] = insts
        cpu["mem"][0] = 5
        cpu["mem"][1] = 7
        add_history("Program loaded.")
    else:
        add_history("No valid instructions found.")
    return redirect(url_for("index"))


@app.route("/step", methods=["POST"])
def step():
    step_once()
    return redirect(url_for("index"))


@app.route("/reset")
def reset():
    reset_cpu()
    add_history("CPU reset.")
    return redirect(url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
