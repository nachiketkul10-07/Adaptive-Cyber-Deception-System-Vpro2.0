import { useEffect, useMemo, useRef, useState } from "react";
import { useMutation } from "@tanstack/react-query";
import { Pause, Play, RotateCcw, Shield, Sparkles, Zap } from "lucide-react";
import { simulationApi } from "@/api/endpoints";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { PageHeader } from "@/components/ui/PageHeader";
import type { LiveSimulationScenario, SimulationStage } from "@/types/api";

const SCENARIO_PRESETS = [
  { id: "normal_original", label: "1. Normal Access", tag: "ORIGINAL" },
  { id: "rbac_denied", label: "2. RBAC Violation", tag: "DENIED" },
  { id: "context_drift_modified", label: "3. Context Drift", tag: "MODIFIED" },
  { id: "anomaly_decoy_sandbox", label: "4. Anomaly → Sandbox", tag: "DECOY" },
  { id: "sandbox_trap_autoblock", label: "5. Trap Lure → Block", tag: "BLOCKED" },
  { id: "unblock_safety_multiplier", label: "6. Unblock Safety 1.26x", tag: "WATCH" },
  { id: "mandatory_location_blocked", label: "7. Location Gate", tag: "LOGIN" },
] as const;

const STATUS_COLORS: Record<SimulationStage["status"], string> = {
  PASS: "#14b8a6",
  WARN: "#f59e0b",
  BLOCK: "#ef4444",
  TRAP: "#fb7185",
  SKIP: "#475569",
};

function decisionBadgeClass(decision: string): string {
  if (decision === "ORIGINAL") return "border-teal-500/40 bg-teal-500/15 text-teal-300";
  if (decision === "MODIFIED") return "border-amber-500/40 bg-amber-500/15 text-amber-300";
  if (decision === "DECOY") return "border-rose-500/40 bg-rose-500/15 text-rose-300";
  return "border-red-500/50 bg-red-500/20 text-red-300";
}

function drawRoundedRect(
  ctx: CanvasRenderingContext2D,
  x: number,
  y: number,
  w: number,
  h: number,
  r: number,
) {
  ctx.beginPath();
  ctx.moveTo(x + r, y);
  ctx.lineTo(x + w - r, y);
  ctx.quadraticCurveTo(x + w, y, x + w, y + r);
  ctx.lineTo(x + w, y + h - r);
  ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
  ctx.lineTo(x + r, y + h);
  ctx.quadraticCurveTo(x, y + h, x, y + h - r);
  ctx.lineTo(x, y + r);
  ctx.quadraticCurveTo(x, y, x + r, y);
  ctx.closePath();
}

export function LiveSimulatorView() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [scenarios, setScenarios] = useState<LiveSimulationScenario[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);
  const [activeStageIndex, setActiveStageIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [runAllMode, setRunAllMode] = useState(false);
  const [speed, setSpeed] = useState<1 | 2>(1);
  const [selectedId, setSelectedId] = useState<string>("ALL");
  const [error, setError] = useState<string | null>(null);

  const runMutation = useMutation({
    mutationFn: (scenarioId: string) => simulationApi.run(scenarioId),
    onSuccess: (data, scenarioId) => {
      setError(null);
      setScenarios(data.scenarios);
      setActiveIndex(0);
      setActiveStageIndex(0);
      setRunAllMode(scenarioId === "ALL");
      setIsPlaying(true);
    },
    onError: (err) => {
      setError(err instanceof Error ? err.message : "Failed to run live simulation.");
      setIsPlaying(false);
    },
  });

  const currentScenario = scenarios[activeIndex] ?? null;

  // Advance stages & scenarios automatically while playing
  useEffect(() => {
    if (!isPlaying || !currentScenario) return;
    const stepMs = speed === 2 ? 650 : 1200;
    const timer = window.setInterval(() => {
      setActiveStageIndex((prevStage) => {
        if (prevStage < currentScenario.stages.length - 1) {
          return prevStage + 1;
        }
        if (runAllMode && activeIndex < scenarios.length - 1) {
          setActiveIndex((idx) => idx + 1);
          return 0;
        }
        setIsPlaying(false);
        return prevStage;
      });
    }, stepMs);
    return () => window.clearInterval(timer);
  }, [isPlaying, currentScenario, runAllMode, activeIndex, scenarios.length, speed]);

  // 60fps HTML5 Canvas animation loop
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let rafId = 0;
    let packetProgress = 0;
    let lastTime = performance.now();

    const render = (now: number) => {
      const dt = Math.min(0.05, (now - lastTime) / 1000);
      lastTime = now;

      const dpr = window.devicePixelRatio || 1;
      const rect = canvas.getBoundingClientRect();
      const width = Math.max(640, rect.width || 760);
      const height = 380;
      if (canvas.width !== Math.floor(width * dpr) || canvas.height !== Math.floor(height * dpr)) {
        canvas.width = Math.floor(width * dpr);
        canvas.height = Math.floor(height * dpr);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      // Background
      ctx.fillStyle = "#080f14";
      ctx.fillRect(0, 0, width, height);

      // Cyber grid
      ctx.strokeStyle = "rgba(20, 184, 166, 0.06)";
      ctx.lineWidth = 1;
      for (let gx = 0; gx < width; gx += 32) {
        ctx.beginPath();
        ctx.moveTo(gx, 0);
        ctx.lineTo(gx, height);
        ctx.stroke();
      }
      for (let gy = 0; gy < height; gy += 32) {
        ctx.beginPath();
        ctx.moveTo(0, gy);
        ctx.lineTo(width, gy);
        ctx.stroke();
      }

      const stages = currentScenario?.stages ?? [
        { name: "Auth & Geo", status: "SKIP" as const, detail: "Ready" },
        { name: "Static RBAC", status: "SKIP" as const, detail: "Ready" },
        { name: "Feature + IF", status: "SKIP" as const, detail: "Ready" },
        { name: "Risk & Trust", status: "SKIP" as const, detail: "Ready" },
        { name: "Policy Router", status: "SKIP" as const, detail: "Ready" },
        { name: "Containment", status: "SKIP" as const, detail: "Ready" },
      ];

      // 2x3 topology layout so labels and arrows have generous breathing room
      const marginX = 95;
      const colSpan = (width - marginX * 2) / 2;
      const row1Y = 108;
      const row2Y = 264;
      const nodes = stages.map((stage, i) => {
        const isTop = i < 3;
        const col = isTop ? i : 5 - i; // snake flow: 0->1->2 then down to 3->4->5
        return {
          x: marginX + col * colSpan,
          y: isTop ? row1Y : row2Y,
          stage,
          index: i,
        };
      });

      // Draw connecting edges
      for (let i = 0; i < nodes.length - 1; i++) {
        const a = nodes[i];
        const b = nodes[i + 1];
        const reached = currentScenario ? i < activeStageIndex : false;
        const edgeColor = reached ? STATUS_COLORS[b.stage.status] : "rgba(148, 163, 184, 0.2)";

        ctx.save();
        ctx.strokeStyle = edgeColor;
        ctx.lineWidth = reached ? 2.5 : 1.5;
        if (!reached) ctx.setLineDash([6, 6]);
        ctx.beginPath();
        ctx.moveTo(a.x, a.y);
        ctx.lineTo(b.x, b.y);
        ctx.stroke();
        ctx.restore();
      }

      // Animated traveling packet along active edge
      if (currentScenario && activeStageIndex > 0) {
        packetProgress = (packetProgress + dt * (speed === 2 ? 2.1 : 1.2)) % 1;
        const fromNode = nodes[activeStageIndex - 1];
        const toNode = nodes[activeStageIndex];
        const px = fromNode.x + (toNode.x - fromNode.x) * packetProgress;
        const py = fromNode.y + (toNode.y - fromNode.y) * packetProgress;
        const pColor = STATUS_COLORS[toNode.stage.status];

        ctx.save();
        ctx.shadowColor = pColor;
        ctx.shadowBlur = 16;
        ctx.fillStyle = pColor;
        ctx.beginPath();
        ctx.arc(px, py, 6, 0, Math.PI * 2);
        ctx.fill();
        ctx.restore();
      }

      // Draw nodes
      const boxW = 148;
      const boxH = 74;
      nodes.forEach((node) => {
        const isCurrent = currentScenario && node.index === activeStageIndex;
        const isDone = currentScenario && node.index <= activeStageIndex;
        const color = isDone ? STATUS_COLORS[node.stage.status] : "#334155";

        if (isCurrent) {
          const pulse = 0.45 + 0.35 * Math.sin(now / 180);
          ctx.save();
          ctx.strokeStyle = color;
          ctx.globalAlpha = pulse;
          ctx.lineWidth = 3;
          drawRoundedRect(ctx, node.x - boxW / 2 - 6, node.y - boxH / 2 - 6, boxW + 12, boxH + 12, 14);
          ctx.stroke();
          ctx.restore();
        }

        ctx.save();
        ctx.fillStyle = isDone ? "rgba(15, 23, 32, 0.96)" : "rgba(15, 23, 32, 0.72)";
        ctx.strokeStyle = color;
        ctx.lineWidth = isCurrent ? 2.2 : 1.4;
        drawRoundedRect(ctx, node.x - boxW / 2, node.y - boxH / 2, boxW, boxH, 10);
        ctx.fill();
        ctx.stroke();

        // Step number + Node title
        ctx.fillStyle = isDone ? "#f8fafc" : "#94a3b8";
        ctx.font = "600 12px Inter, system-ui, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText(`${node.index + 1}. ${node.stage.name}`, node.x, node.y - 10);

        // Status pill inside node
        const badgeText = currentScenario ? (isDone ? node.stage.status : "PENDING") : "IDLE";
        ctx.fillStyle = isDone ? color : "#64748b";
        ctx.font = "700 11px ui-monospace, monospace";
        ctx.fillText(badgeText, node.x, node.y + 14);
        ctx.restore();
      });

      // Top HUD Banner inside canvas
      ctx.save();
      ctx.fillStyle = "rgba(15, 23, 32, 0.85)";
      drawRoundedRect(ctx, 16, 14, width - 32, 34, 8);
      ctx.fill();
      ctx.strokeStyle = "rgba(20, 184, 166, 0.25)";
      ctx.lineWidth = 1;
      ctx.stroke();

      ctx.fillStyle = "#e2e8f0";
      ctx.font = "600 12px ui-monospace, monospace";
      ctx.textAlign = "left";
      const hudTitle = currentScenario
        ? `SCENARIO ${activeIndex + 1}/${scenarios.length}: ${currentScenario.title.toUpperCase()}`
        : "ADCS LIVE PIPELINE SIMULATOR — SELECT A SITUATION OR CLICK 'RUN FULL DEMO'";
      ctx.fillText(hudTitle, 28, 35);

      if (currentScenario) {
        const dec = currentScenario.metrics.decision;
        ctx.textAlign = "right";
        ctx.fillStyle =
          dec === "ORIGINAL" ? "#2dd4bf" : dec === "MODIFIED" ? "#fbbf24" : "#fb7185";
        ctx.fillText(`OUTCOME: ${dec}`, width - 28, 35);
      }
      ctx.restore();

      rafId = window.requestAnimationFrame(render);
    };

    rafId = window.requestAnimationFrame(render);
    return () => window.cancelAnimationFrame(rafId);
  }, [currentScenario, activeIndex, activeStageIndex, scenarios.length, speed]);

  const activeStage = currentScenario?.stages[activeStageIndex];
  const presetList = useMemo(() => SCENARIO_PRESETS, []);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Live Cyber Deception Simulator"
        description="Real-engine interactive pipeline visualization across normal access, RBAC denial, context drift, Isolation Forest decoys, sandbox traps, and unblock safety scoring."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <Button
              size="sm"
              variant="primary"
              disabled={runMutation.isPending}
              onClick={() => {
                setSelectedId("ALL");
                runMutation.mutate("ALL");
              }}
            >
              <Zap size={14} />
              {runMutation.isPending && selectedId === "ALL" ? "Running…" : "Run Full Demo"}
            </Button>
            {currentScenario && (
              <>
                <Button size="sm" variant="secondary" onClick={() => setIsPlaying((p) => !p)}>
                  {isPlaying ? <Pause size={14} /> : <Play size={14} />}
                  {isPlaying ? "Pause" : "Play"}
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => setSpeed((s) => (s === 1 ? 2 : 1))}
                >
                  {speed}x Speed
                </Button>
                <Button
                  size="sm"
                  variant="secondary"
                  onClick={() => {
                    setActiveIndex(0);
                    setActiveStageIndex(0);
                    setIsPlaying(true);
                  }}
                >
                  <RotateCcw size={14} /> Replay
                </Button>
              </>
            )}
          </div>
        }
      />

      {/* Situation Selector */}
      <Card className="p-4">
        <div className="mb-2 flex items-center justify-between">
          <span className="text-xs font-semibold uppercase tracking-wider text-[color:var(--color-text-muted)]">
            Select Specific Situation to Visualize
          </span>
          <span className="text-xs text-[color:var(--color-text-muted)]">
            Powered by live ADCS Risk, Trust, Policy &amp; Sandbox engines (isolated temp workspace)
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          {presetList.map((preset) => {
            const isSelected = currentScenario?.id === preset.id;
            return (
              <button
                key={preset.id}
                type="button"
                disabled={runMutation.isPending}
                onClick={() => {
                  setSelectedId(preset.id);
                  runMutation.mutate(preset.id);
                }}
                className={`flex items-center gap-2 rounded-lg border px-3 py-2 text-xs font-medium transition-all ${
                  isSelected
                    ? "border-[color:var(--color-primary-500)] bg-[color:var(--color-primary-500)]/15 text-[color:var(--color-primary-400)]"
                    : "border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] text-[color:var(--color-text-secondary)] hover:border-[color:var(--color-primary-500)]/50 hover:text-[color:var(--color-text-primary)]"
                }`}
              >
                <span>{preset.label}</span>
                <span className="rounded bg-black/30 px-1.5 py-0.5 font-mono text-[10px]">
                  {preset.tag}
                </span>
              </button>
            );
          })}
        </div>
        {error && <p className="mt-3 text-xs text-red-400">{error}</p>}
      </Card>

      {/* Main Canvas + Telemetry Split */}
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="p-4 lg:col-span-2">
          <div className="overflow-hidden rounded-lg border border-[color:var(--color-border-subtle)]">
            <canvas ref={canvasRef} className="block h-[380px] w-full" />
          </div>

          {currentScenario && (
            <div className="mt-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-[color:var(--color-text-primary)]">
                    {currentScenario.title}
                  </h3>
                  <p className="text-xs text-[color:var(--color-text-muted)]">
                    {currentScenario.subtitle}
                  </p>
                </div>
                <span
                  className={`rounded-md border px-2.5 py-1 font-mono text-xs font-semibold ${decisionBadgeClass(
                    currentScenario.metrics.decision,
                  )}`}
                >
                  {currentScenario.metrics.decision}
                </span>
              </div>

              {activeStage && (
                <div className="rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-3 text-xs">
                  <span className="font-semibold text-[color:var(--color-primary-400)]">
                    Active Stage ({activeStage.name}):
                  </span>{" "}
                  <span className="text-[color:var(--color-text-primary)]">{activeStage.detail}</span>
                </div>
              )}

              <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
                {currentScenario.stages.map((st, idx) => (
                  <button
                    key={st.name}
                    type="button"
                    onClick={() => {
                      setIsPlaying(false);
                      setActiveStageIndex(idx);
                    }}
                    className={`rounded border p-2 text-left text-xs transition-colors ${
                      idx === activeStageIndex
                        ? "border-[color:var(--color-primary-500)] bg-[color:var(--color-primary-500)]/10"
                        : "border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-0)]/60"
                    }`}
                  >
                    <div className="flex items-center justify-between font-medium">
                      <span>
                        {idx + 1}. {st.name}
                      </span>
                      <span
                        className="font-mono text-[10px]"
                        style={{ color: STATUS_COLORS[st.status] }}
                      >
                        {st.status}
                      </span>
                    </div>
                    <p className="mt-1 truncate text-[11px] text-[color:var(--color-text-muted)]">
                      {st.detail}
                    </p>
                  </button>
                ))}
              </div>
            </div>
          )}
        </Card>

        {/* Right Telemetry & Output Preview */}
        <Card className="flex flex-col gap-4 p-4">
          <div className="flex items-center gap-2 border-b border-[color:var(--color-border-subtle)] pb-2">
            <Shield size={16} className="text-[color:var(--color-primary-400)]" />
            <h3 className="text-sm font-semibold">Live Engine Telemetry</h3>
          </div>

          {!currentScenario ? (
            <div className="flex flex-1 flex-col items-center justify-center py-12 text-center text-xs text-[color:var(--color-text-muted)]">
              <Sparkles size={28} className="mb-3 text-[color:var(--color-primary-400)]/70" />
              <p>Choose any situation above or click <strong>Run Full Demo</strong> to inspect real-time risk, Isolation Forest, trust, and deception outputs.</p>
            </div>
          ) : (
            <>
              <div className="space-y-1.5 rounded-lg border border-[color:var(--color-border-subtle)] bg-[color:var(--color-surface-1)] p-3 text-xs">
                <div className="flex justify-between">
                  <span className="text-[color:var(--color-text-muted)]">Actor</span>
                  <span className="font-mono">{currentScenario.user_context.username} ({currentScenario.user_context.role})</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[color:var(--color-text-muted)]">Department</span>
                  <span>{currentScenario.user_context.department}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[color:var(--color-text-muted)]">Device / Geo</span>
                  <span className="font-mono text-[11px]">{currentScenario.user_context.device} · {currentScenario.user_context.location}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-[color:var(--color-text-muted)]">Target File</span>
                  <span className="font-mono text-[11px]">{currentScenario.user_context.target_file}</span>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2 text-xs">
                <div className="rounded border border-[color:var(--color-border-subtle)] p-2.5">
                  <div className="text-[11px] text-[color:var(--color-text-muted)]">Effective Risk</div>
                  <div className="mt-0.5 font-mono text-base font-bold text-amber-300">
                    {currentScenario.metrics.effective_risk.toFixed(2)}
                  </div>
                </div>
                <div className="rounded border border-[color:var(--color-border-subtle)] p-2.5">
                  <div className="text-[11px] text-[color:var(--color-text-muted)]">IF Anomaly</div>
                  <div className="mt-0.5 font-mono text-base font-bold text-rose-300">
                    {currentScenario.metrics.anomaly_score.toFixed(2)}
                  </div>
                </div>
                <div className="rounded border border-[color:var(--color-border-subtle)] p-2.5">
                  <div className="text-[11px] text-[color:var(--color-text-muted)]">User Trust</div>
                  <div className="mt-0.5 font-mono text-base font-bold text-teal-300">
                    {currentScenario.metrics.trust_score.toFixed(2)}
                  </div>
                </div>
                <div className="rounded border border-[color:var(--color-border-subtle)] p-2.5">
                  <div className="text-[11px] text-[color:var(--color-text-muted)]">Unblock Multiplier</div>
                  <div className="mt-0.5 font-mono text-base font-bold text-[color:var(--color-text-primary)]">
                    {currentScenario.metrics.unblock_multiplier.toFixed(2)}x
                  </div>
                </div>
              </div>

              <div>
                <div className="mb-1.5 text-xs font-semibold text-[color:var(--color-text-secondary)]">
                  Delivered Payload / Response Preview
                </div>
                <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded-lg border border-[color:var(--color-border-subtle)] bg-black/40 p-3 font-mono text-[11px] text-teal-200">
                  {currentScenario.preview}
                </pre>
              </div>

              <p className="text-xs text-[color:var(--color-text-muted)]">
                {currentScenario.summary}
              </p>
            </>
          )}
        </Card>
      </div>
    </div>
  );
}
