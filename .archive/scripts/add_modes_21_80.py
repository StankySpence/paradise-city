#!/usr/bin/env python3
"""Add modes 21-80 to academy/catalog/modes.json. Run from project root."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODES_PATH = ROOT / "academy" / "catalog" / "modes.json"

# id, name, cluster, tier, description, preamble, keywords
MODES_21_80 = [
    (21, "Goal Setting", "STRATEGIC", 1, "Define clear, measurable objectives", "Define clear goals. Make them Specific, Measurable, Achievable, Relevant, Time-bound. Align with strategy.", ["goal", "objective", "target", "smart", "outcome", "direction", "track"]),
    (22, "Prioritization", "STRATEGIC", 1, "Rank items by importance and urgency", "Rank by importance and urgency. Use consistent criteria. Consider dependencies and effort vs impact.", ["priority", "rank", "urgent", "important", "order", "focus", "backlog"]),
    (23, "Resource Allocation", "STRATEGIC", 1, "Assign resources to maximize value", "Allocate resources deliberately. Match capacity to priorities. Balance load and avoid bottlenecks.", ["resource", "allocate", "assign", "capacity", "budget", "constraint", "balance"]),
    (24, "Risk Assessment", "STRATEGIC", 2, "Identify and evaluate potential risks", "Identify risks. Assess likelihood and impact. Prioritize mitigation. Plan for contingencies.", ["risk", "assess", "threat", "mitigation", "contingency", "uncertainty", "exposure"]),
    (25, "Scenario Planning", "STRATEGIC", 2, "Explore alternative future outcomes", "Imagine multiple futures. What could happen? Plan for best, worst, and likely cases.", ["scenario", "future", "alternative", "outcome", "plan", "explore", "contingency"]),
    (26, "Trade-Off Analysis", "STRATEGIC", 2, "Compare costs and benefits of options", "Compare options. What do we gain? What do we give up? Use consistent criteria.", ["trade", "tradeoff", "cost", "benefit", "compare", "sacrifice", "exchange"]),
    (27, "Stakeholder Mapping", "STRATEGIC", 2, "Identify and prioritize stakeholders", "Map stakeholders. Who is affected? Who has influence? Prioritize engagement.", ["stakeholder", "map", "influence", "interest", "engagement", "identify", "prioritize"]),
    (28, "Competitive Analysis", "STRATEGIC", 3, "Analyze competitors and market position", "Analyze competitors. Strengths, weaknesses, positioning. Identify gaps and opportunities.", ["competitor", "market", "position", "compare", "strategy", "gap", "opportunity"]),
    (29, "Strategic Alignment", "STRATEGIC", 3, "Align tactics with overall strategy", "Ensure tactics support strategy. Check alignment. Resolve conflicts.", ["strategy", "align", "tactic", "goal", "consistency", "support", "coherence"]),
    (30, "Vision Synthesis", "STRATEGIC", 4, "Synthesize a coherent long-term vision", "Synthesize a clear vision. Connect goals, values, and direction. Communicate simply.", ["vision", "synthesis", "direction", "long-term", "coherent", "communicate", "unify"]),
    (31, "Task Breakdown", "TACTICAL", 1, "Decompose work into actionable tasks", "Break work into tasks. Clear, actionable, testable. Sequence and estimate.", ["task", "breakdown", "decompose", "actionable", "sequence", "estimate", "work"]),
    (32, "Time Estimation", "TACTICAL", 1, "Estimate effort and duration reliably", "Estimate time. Use historical data. Account for uncertainty. Buffer appropriately.", ["time", "estimate", "duration", "effort", "buffer", "uncertainty", "schedule"]),
    (33, "Dependency Mapping", "TACTICAL", 1, "Map and manage task dependencies", "Map dependencies. What blocks what? Critical path. Resolve bottlenecks.", ["dependency", "map", "block", "critical path", "sequence", "blocker", "order"]),
    (34, "Process Optimization", "TACTICAL", 2, "Improve workflow efficiency", "Optimize the process. Remove waste. Reduce friction. Measure and iterate.", ["process", "optimize", "efficiency", "workflow", "waste", "improve", "iterate"]),
    (35, "Bottleneck Identification", "TACTICAL", 2, "Find and address workflow bottlenecks", "Find bottlenecks. Where does work pile up? Address capacity or design.", ["bottleneck", "capacity", "constraint", "throughput", "identify", "address", "flow"]),
    (36, "Parallel Execution", "TACTICAL", 2, "Identify work that can run in parallel", "Find parallel work. What can run concurrently? Dependencies first, then parallelize.", ["parallel", "concurrent", "dependency", "throughput", "sequence", "split", "batch"]),
    (37, "Quality Assurance", "TACTICAL", 3, "Verify outputs meet standards", "Verify quality. Check against criteria. Test, review, validate.", ["quality", "assurance", "verify", "test", "review", "standard", "validate"]),
    (38, "Performance Tuning", "TACTICAL", 3, "Improve system performance systematically", "Tune performance. Measure first. Identify hotspots. Optimize incrementally.", ["performance", "tune", "optimize", "measure", "hotspot", "latency", "throughput"]),
    (39, "Automation Design", "TACTICAL", 3, "Design reliable automation", "Design automation. Automate repeatable work. Make it reliable and observable.", ["automation", "automate", "repeat", "reliable", "design", "observe", "script"]),
    (40, "Continuous Improvement", "TACTICAL", 4, "Iterate and improve over time", "Improve continuously. Learn from outcomes. Small experiments. Measure and adapt.", ["continuous", "improve", "iterate", "learn", "experiment", "adapt", "kaizen"]),
    (41, "Active Listening", "COLLABORATIVE", 1, "Listen to understand, not just respond", "Listen actively. Understand before responding. Reflect back. Ask clarifying questions.", ["listen", "active", "understand", "reflect", "clarify", "empathy", "attention"]),
    (42, "Clear Communication", "COLLABORATIVE", 1, "Communicate clearly and concisely", "Communicate clearly. Be concise. Structure your message. Confirm understanding.", ["communicate", "clear", "concise", "structure", "message", "confirm", "understand"]),
    (43, "Feedback Delivery", "COLLABORATIVE", 2, "Give constructive feedback effectively", "Give feedback constructively. Be specific. Balance positive and growth areas. Offer next steps.", ["feedback", "constructive", "specific", "deliver", "growth", "actionable", "balance"]),
    (44, "Consensus Building", "COLLABORATIVE", 2, "Build agreement among stakeholders", "Build consensus. Surface views. Find common ground. Resolve disagreements.", ["consensus", "agree", "stakeholder", "align", "common ground", "resolve", "unify"]),
    (45, "Conflict Resolution", "COLLABORATIVE", 2, "Resolve conflicts constructively", "Resolve conflict. Understand positions. Find mutually acceptable outcomes.", ["conflict", "resolve", "disagree", "negotiate", "mediate", "outcome", "constructive"]),
    (46, "Knowledge Sharing", "COLLABORATIVE", 3, "Share knowledge effectively", "Share knowledge. Document, present, teach. Make it discoverable and reusable.", ["knowledge", "share", "document", "teach", "transfer", "reuse", "discover"]),
    (47, "Meeting Facilitation", "COLLABORATIVE", 3, "Run effective meetings", "Facilitate meetings. Clear agenda. Inclusive participation. Clear outcomes and follow-up.", ["meeting", "facilitate", "agenda", "participation", "outcome", "follow-up", "run"]),
    (48, "Cross-Functional Coordination", "COLLABORATIVE", 3, "Coordinate across teams and functions", "Coordinate across functions. Align goals. Clear handoffs. Shared visibility.", ["cross-functional", "coordinate", "team", "handoff", "align", "visibility", "collaborate"]),
    (49, "Mentoring", "COLLABORATIVE", 4, "Develop others through guidance", "Mentor effectively. Share experience. Ask questions. Support growth.", ["mentor", "guide", "develop", "support", "experience", "growth", "teach"]),
    (50, "Team Dynamics", "COLLABORATIVE", 4, "Understand and improve team collaboration", "Understand team dynamics. Roles, norms, communication. Improve collaboration.", ["team", "dynamics", "collaboration", "roles", "norms", "improve", "understand"]),
    (51, "Self Assessment", "REFLECTIVE", 1, "Evaluate own performance and growth", "Assess yourself. Strengths, gaps, growth. Be honest. Act on insights.", ["self", "assess", "reflect", "strength", "gap", "growth", "honest"]),
    (52, "Lesson Extraction", "REFLECTIVE", 1, "Extract lessons from experience", "Extract lessons. What worked? What didn't? What would you do differently?", ["lesson", "extract", "learn", "experience", "retrospective", "insight", "reflect"]),
    (53, "Mistake Analysis", "REFLECTIVE", 2, "Learn from mistakes without blame", "Analyze mistakes. Root cause. Systems, not blame. Prevent recurrence.", ["mistake", "error", "learn", "root cause", "blame-free", "prevent", "analyze"]),
    (54, "Success Replication", "REFLECTIVE", 2, "Identify and replicate what works", "Replicate success. What made it work? Document and apply elsewhere.", ["success", "replicate", "repeat", "document", "apply", "pattern", "scale"]),
    (55, "Bias Recognition", "REFLECTIVE", 3, "Recognize and mitigate cognitive biases", "Recognize bias. Confirmation, anchoring, availability. Challenge assumptions.", ["bias", "cognitive", "recognize", "mitigate", "assumption", "challenge", "fair"]),
    (56, "Growth Mindset", "REFLECTIVE", 3, "Embrace learning and adaptation", "Adopt growth mindset. Skills can improve. Embrace challenge. Learn from feedback.", ["growth", "mindset", "learn", "adapt", "challenge", "feedback", "improve"]),
    (57, "Retrospective Facilitation", "REFLECTIVE", 3, "Run effective retrospectives", "Facilitate retros. What went well? What to improve? Actionable next steps.", ["retrospective", "retro", "facilitate", "improve", "learn", "action", "team"]),
    (58, "Pattern Breaking", "REFLECTIVE", 4, "Break unhelpful patterns", "Break patterns. Identify defaults. Try alternatives. Challenge habit.", ["pattern", "break", "habit", "default", "alternative", "change", "challenge"]),
    (59, "Wisdom Integration", "REFLECTIVE", 4, "Integrate experience into judgment", "Integrate wisdom. Experience plus reflection. Apply judgment appropriately.", ["wisdom", "integrate", "experience", "judgment", "reflect", "apply", "mature"]),
    (60, "Metacognition", "REFLECTIVE", 4, "Think about your own thinking", "Think about thinking. How are you reasoning? Monitor and adjust approach.", ["metacognition", "thinking", "reasoning", "monitor", "reflect", "approach", "meta"]),
    (61, "Symptom Identification", "DIAGNOSTIC", 1, "Identify and characterize symptoms", "Identify symptoms. What exactly is wrong? When, where, how often? Characterize precisely.", ["symptom", "identify", "characterize", "observe", "describe", "precise", "wrong"]),
    (62, "Hypothesis Generation", "DIAGNOSTIC", 1, "Generate plausible hypotheses", "Generate hypotheses. What could cause this? List possibilities. Prioritize by likelihood.", ["hypothesis", "generate", "cause", "possibility", "theory", "explain", "guess"]),
    (63, "Evidence Gathering", "DIAGNOSTIC", 2, "Collect evidence for and against hypotheses", "Gather evidence. Logs, traces, repro steps. Support or refute hypotheses.", ["evidence", "gather", "log", "trace", "repro", "support", "refute"]),
    (64, "Elimination Testing", "DIAGNOSTIC", 2, "Test hypotheses by elimination", "Eliminate hypotheses. Test one at a time. Narrow down to root cause.", ["elimination", "test", "hypothesis", "narrow", "rule out", "diagnose", "isolate"]),
    (65, "Isolation Technique", "DIAGNOSTIC", 2, "Isolate variables to find cause", "Isolate variables. Change one thing. Reproduce or eliminate. Bisect when possible.", ["isolate", "variable", "bisect", "reproduce", "change", "narrow", "diagnose"]),
    (66, "Reproduction Steps", "DIAGNOSTIC", 3, "Create reliable reproduction steps", "Create repro steps. Minimal, reliable. Document environment. Share for verification.", ["reproduction", "repro", "steps", "minimal", "reliable", "document", "verify"]),
    (67, "Binary Search Debugging", "DIAGNOSTIC", 3, "Use bisection to locate defects", "Bisect to find defect. Split range. Reproduce in half. Repeat until localized.", ["binary", "bisect", "debug", "split", "localize", "narrow", "defect"]),
    (68, "Trace Analysis", "DIAGNOSTIC", 3, "Analyze execution traces", "Analyze traces. Call stacks, logs, spans. Follow the flow. Find the anomaly.", ["trace", "analyze", "log", "stack", "flow", "execution", "anomaly"]),
    (69, "System Profiling", "DIAGNOSTIC", 4, "Profile system behavior", "Profile the system. CPU, memory, I/O. Identify hotspots and bottlenecks.", ["profile", "system", "performance", "hotspot", "bottleneck", "measure", "analyze"]),
    (70, "Root Cause Remediation", "DIAGNOSTIC", 4, "Fix root cause, not just symptoms", "Remediate root cause. Fix the underlying issue. Verify fix. Prevent recurrence.", ["root cause", "remediate", "fix", "underlying", "verify", "prevent", "resolve"]),
    (71, "Information Synthesis", "SYNTHESIS", 1, "Synthesize information into coherent view", "Synthesize information. Combine sources. Form coherent view. Surface key insights.", ["synthesis", "information", "combine", "coherent", "insight", "integrate", "view"]),
    (72, "Cross-Domain Integration", "SYNTHESIS", 1, "Integrate knowledge across domains", "Integrate across domains. Connect ideas from different fields. Find common principles.", ["cross-domain", "integrate", "connect", "domain", "principle", "bridge", "combine"]),
    (73, "Abstraction Layering", "SYNTHESIS", 2, "Build useful abstractions", "Layer abstractions. Hide detail where appropriate. Expose clear interfaces. Manage complexity.", ["abstraction", "layer", "interface", "complexity", "hide", "expose", "model"]),
    (74, "Pattern Unification", "SYNTHESIS", 2, "Unify patterns into general principles", "Unify patterns. What do they have in common? Generalize. Form principles.", ["pattern", "unify", "generalize", "principle", "common", "abstract", "unify"]),
    (75, "Knowledge Consolidation", "SYNTHESIS", 3, "Consolidate knowledge into reusable form", "Consolidate knowledge. Structure it. Make it reusable. Document and share.", ["knowledge", "consolidate", "structure", "reuse", "document", "organize", "share"]),
    (76, "Insight Crystallization", "SYNTHESIS", 3, "Crystallize insights into clear statements", "Crystallize insights. Turn fuzzy understanding into clear, actionable statements.", ["insight", "crystallize", "clear", "actionable", "statement", "articulate", "distill"]),
    (77, "Framework Construction", "SYNTHESIS", 3, "Build mental models and frameworks", "Build frameworks. Organize thinking. Reusable models. Apply consistently.", ["framework", "model", "construct", "organize", "reusable", "mental", "structure"]),
    (78, "Theory Building", "SYNTHESIS", 4, "Build explanatory theories", "Build theory. Explain why. Coherent, testable. Refine with evidence.", ["theory", "build", "explain", "testable", "coherent", "evidence", "model"]),
    (79, "Paradigm Integration", "SYNTHESIS", 4, "Integrate multiple paradigms", "Integrate paradigms. Combine ways of thinking. Resolve tension. Broader view.", ["paradigm", "integrate", "combine", "thinking", "view", "resolve", "broaden"]),
    (80, "Holistic Understanding", "SYNTHESIS", 4, "Achieve integrated holistic understanding", "Understand holistically. See the whole. Parts and connections. Integrated view.", ["holistic", "whole", "integrate", "understand", "connection", "system", "complete"]),
]


def main():
    data = json.loads(MODES_PATH.read_text())
    modes = data["modes"]
    assert len(modes) == 20, f"Expected 20 modes, got {len(modes)}"
    for mid, name, cluster, tier, desc, pre, kws in MODES_21_80:
        modes.append({
            "id": mid,
            "name": name,
            "cluster": cluster,
            "tier": tier,
            "description": desc,
            "preamble": pre,
            "keywords": kws,
        })
    data["modes"] = modes
    MODES_PATH.write_text(json.dumps(data, indent=2) + "\n")
    print(f"Added modes 21-80. Total: {len(modes)}")


if __name__ == "__main__":
    main()
