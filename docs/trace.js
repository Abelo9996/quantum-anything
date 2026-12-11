// Signing and encryption from the two checked-in vault transcripts.
const profiles = [
  {
    name: "Classical",
    key: "classical",
    before: ["Ed25519", "HPKE-X25519"],
    after: ["Ed25519", "HPKE-X25519"],
  },
  {
    name: "Hybrid",
    key: "hybrid",
    before: ["Ed25519", "HPKE-X25519"],
    after: ["ML-DSA-65", "HPKE-MLKEM768-X25519"],
  },
  {
    name: "High",
    key: "high",
    before: ["Ed25519", "HPKE-X25519"],
    after: ["ML-DSA-87", "HPKE-MLKEM1024-P-384"],
  },
];

function drawTrace() {
  if (location.hash === "#jose-operations") {
    document.getElementById("jose-operations").open = true;
    if (document.body.dataset.run) return;
  }
  const mode = location.hash === "#after" ? "after" : "before";
  const migrated = mode === "after";
  document.body.dataset.run = mode;
  for (const value of ["before", "after"]) {
    const link = document.getElementById(value + "-link");
    if (value === mode) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }

  const fragment = document.createDocumentFragment();
  for (const profile of profiles) {
    const row = document.createElement("div");
    row.className = "trace " + profile.key;
    const name = document.createElement("h3");
    name.textContent = profile.name;
    row.append(name);
    for (const [index, value] of profile[mode].entries()) {
      const group = document.createElement("div");
      group.className = "operation";
      const label = document.createElement("span");
      label.textContent = index === 0 ? "Signature" : "Encryption";
      const algorithm = document.createElement("code");
      algorithm.textContent = value;
      group.append(label, algorithm);
      row.append(group);
    }
    const test = document.createElement("span");
    test.className = "pass";
    test.textContent = "✓ Tests pass";
    row.append(test);
    fragment.append(row);
  }
  document.getElementById("traces").replaceChildren(fragment);
  document.getElementById("verdict").textContent = migrated
    ? "AGILE"
    : "NOT AGILE";
  document.getElementById("finding").textContent = migrated
    ? "16 code paths changed algorithm. Explicit compatibility rules cover older notes and licenses."
    : "9 code paths stayed fixed across all three profiles. The hybrid and high settings never reached the intended algorithms.";
  document.getElementById("vault-dir").textContent = "examples/vault-" + mode;
  document.getElementById("run-exit").textContent = migrated
    ? "The migrated vault exits 0 with an AGILE verdict."
    : "The original vault exits 1 with a NOT AGILE verdict.";
  document.getElementById("transcript").href = "assets/demo-" + mode + ".txt";
  document.getElementById("source").href =
    "https://github.com/Abelo9996/quantum-anything/tree/main/examples/vault-" +
    mode;
}

window.addEventListener("hashchange", drawTrace);
drawTrace();
