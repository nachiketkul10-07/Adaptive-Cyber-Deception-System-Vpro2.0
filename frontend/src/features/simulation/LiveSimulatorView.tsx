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
  { id: "cross_dept_timer_trace", label: "8. Approval Timer → Trace", tag: "MODIFIED" },
  { id: "same_dept_behavioral_geo", label: "9. Same-Dept Geo & Hours", tag: "DECOY" },
  { id: "decoy_observation_buffer", label: "10. Observation Buffer 2+1", tag: "DECOY" },
  { id: "adaptive_access_and_unsandbox", label: "11. Adaptive & Un-sandbox", tag: "WATCH" },
] as const;

const STATUS_COLORS: Record<SimulationStage["status"], string> = {
  PASS: "#2dd4bf",
  WARN: "#f59e0b",
  BLOCK: "#ef4444",
  TRAP: "#fb7185",
  SKIP: "#64748b",
};

function decisionColor(decision: string): string {
  if (decision === "ORIGINAL") return "#2dd4bf";
  if (decision === "MODIFIED") return "#fbbf24";
  if (decision === "DECOY") return "#fb7185";
  return "#ef4444";
}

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

function drawTruncatedText(
  ctx: CanvasRenderingContext2D,
  text: string,
  x: number,
  y: number,
  maxWidth: number,
) {
  if (ctx.measureText(text).width <= maxWidth) {
    ctx.fillText(text, x, y);
    return;
  }
  let clipped = text;
  while (clipped.length > 3 && ctx.measureText(`${clipped}…`).width > maxWidth) {
    clipped = clipped.slice(0, -1);
  }
  ctx.fillText(`${clipped}…`, x, y);
}

export function LiveSimulatorView() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [scenarios, setScenarios] = useState<LiveSimulationScenario[]>([]);
  const [activeIndex, setActiveIndex] = useState(0);
  const [activeStageIndex, setActiveStageIndex] = useState(0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [runAllMode, setRunAllMode] = useState(false);
  const [speed, setSpeed] = useState<0.5 | 1 | 2>(1);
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

  // Normal human-readable pacing: 1x = 2.3s per stage, 0.5x = 3.8s, 2x = 1.2s
  useEffect(() => {
    if (!isPlaying || !currentScenario) return;
    const stepMs = speed === 0.5 ? 3800 : speed === 1 ? 2300 : 1200;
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

  // 60fps Computer-to-Computer HTML5 Canvas renderer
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
      const width = Math.max(760, rect.width || 880);
      const height = 430;
      if (canvas.width !== Math.floor(width * dpr) || canvas.height !== Math.floor(height * dpr)) {
        canvas.width = Math.floor(width * dpr);
        canvas.height = Math.floor(height * dpr);
      }
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      // Background + crisp cyber grid
      ctx.fillStyle = "#080f14";
      ctx.fillRect(0, 0, width, height);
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

      // Top HUD Banner
      ctx.save();
      ctx.fillStyle = "rgba(13, 22, 30, 0.94)";
      drawRoundedRect(ctx, 14, 12, width - 28, 36, 8);
      ctx.fill();
      ctx.strokeStyle = "rgba(45, 212, 191, 0.28)";
      ctx.lineWidth = 1;
      ctx.stroke();

      ctx.fillStyle = "#e2e8f0";
      ctx.font = "600 12px ui-monospace, monospace";
      ctx.textAlign = "left";
      const hudTitle = currentScenario
        ? `SCENARIO ${activeIndex + 1}/${scenarios.length}: ${currentScenario.title.toUpperCase()}`
        : "COMPUTER-TO-COMPUTER ADCS SIMULATOR — SELECT A SITUATION OR CLICK 'RUN FULL DEMO'";
      drawTruncatedText(ctx, hudTitle, 26, 34, width - 230);

      if (currentScenario) {
        const dec = currentScenario.metrics.decision;
        ctx.textAlign = "right";
        ctx.fillStyle = decisionColor(dec);
        ctx.fillText(`OUTCOME: ${dec}`, width - 26, 34);
      }
      ctx.restore();

      // Layout geometry: Left = Client Computer, Center = Network Link, Right = ADCS Server
      const pad = 16;
      const clientW = Math.round(width * 0.30);
      const netW = Math.round(width * 0.14);
      const serverX = pad + clientW + netW;
      const serverW = width - serverX - pad;
      const panelY = 60;
      const panelH = height - panelY - 14;

      // 1. LEFT: OUTSIDE — USER COMPUTER (CLIENT)
      ctx.save();
      ctx.fillStyle = "rgba(13, 22, 30, 0.94)";
      ctx.strokeStyle = "rgba(51, 65, 85, 0.9)";
      ctx.lineWidth = 1.2;
      drawRoundedRect(ctx, pad, panelY, clientW, panelH, 10);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#2dd4bf";
      ctx.font = "700 12px Inter, system-ui, sans-serif";
      ctx.textAlign = "left";
      ctx.fillText("OUTSIDE: USER COMPUTER", pad + 14, panelY + 24);

      // Monitor Bezel inside client box
      const monX = pad + 14;
      const monY = panelY + 38;
      const monW = clientW - 28;
      const monH = 210;
      const dec = currentScenario?.metrics.decision ?? "IDLE";
      const stageDone = currentScenario ? activeStageIndex >= currentScenario.stages.length - 1 : false;
      const monBorder = currentScenario && stageDone ? decisionColor(dec) : "#14b8a6";

      ctx.fillStyle = "#060b10";
      ctx.strokeStyle = monBorder;
      ctx.lineWidth = 2;
      drawRoundedRect(ctx, monX, monY, monW, monH, 8);
      ctx.fill();
      ctx.stroke();

      // Monitor stand
      ctx.fillStyle = "#334155";
      ctx.fillRect(monX + monW / 2 - 18, monY + monH, 36, 12);
      drawRoundedRect(ctx, monX + monW / 2 - 48, monY + monH + 12, 96, 6, 3);
      ctx.fill();

      if (currentScenario) {
        const u = currentScenario.user_context;
        ctx.font = "500 11px ui-monospace, monospace";
        ctx.fillStyle = "#f8fafc";
        drawTruncatedText(ctx, `USER : ${u.username} (${u.role})`, monX + 12, monY + 24, monW - 24);
        ctx.fillStyle = "#94a3b8";
        drawTruncatedText(ctx, `DEPT : ${u.department}`, monX + 12, monY + 44, monW - 24);
        drawTruncatedText(ctx, `DEV  : ${u.device}`, monX + 12, monY + 64, monW - 24);
        const geoWarn = /VPN|Proxy|DENIED/i.test(u.location);
        ctx.fillStyle = geoWarn ? "#fbbf24" : "#2dd4bf";
        drawTruncatedText(ctx, `GEO  : ${u.location}`, monX + 12, monY + 84, monW - 24);

        ctx.strokeStyle = "rgba(51, 65, 85, 0.7)";
        ctx.beginPath();
        ctx.moveTo(monX + 12, monY + 100);
        ctx.lineTo(monX + monW - 12, monY + 100);
        ctx.stroke();

        ctx.fillStyle = "#e2e8f0";
        ctx.font = "600 11px Inter, system-ui, sans-serif";
        ctx.fillText("Action on Workstation:", monX + 12, monY + 120);
        ctx.fillStyle = "#2dd4bf";
        ctx.font = "500 11px ui-monospace, monospace";
        drawTruncatedText(ctx, `GET ${u.target_file}`, monX + 12, monY + 140, monW - 24);

        // Status banner on user monitor
        const statusColor = stageDone ? decisionColor(dec) : "#f59e0b";
        ctx.fillStyle = "rgba(17, 29, 39, 0.95)";
        ctx.strokeStyle = statusColor;
        ctx.lineWidth = 1.2;
        drawRoundedRect(ctx, monX + 12, monY + 162, monW - 24, 34, 6);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = statusColor;
        ctx.font = "700 11px ui-monospace, monospace";
        ctx.textAlign = "center";
        ctx.fillText(
          stageDone ? `RECEIVED: ${dec}` : "AWAITING ADCS RESPONSE…",
          monX + monW / 2,
          monY + 183,
        );
      } else {
        ctx.fillStyle = "#64748b";
        ctx.font = "500 11px ui-monospace, monospace";
        ctx.textAlign = "center";
        ctx.fillText("Workstation Idle", monX + monW / 2, monY + 95);
        ctx.fillText("Select a scenario to begin", monX + monW / 2, monY + 116);
      }

      // Client bottom summary box
      ctx.textAlign = "left";
      ctx.fillStyle = "#94a3b8";
      ctx.font = "600 11px Inter, system-ui, sans-serif";
      ctx.fillText("Client Screen Outcome:", pad + 14, monY + monH + 40);
      ctx.fillStyle = currentScenario && stageDone ? decisionColor(dec) : "#64748b";
      ctx.font = "500 11px ui-monospace, monospace";
      const clientHint = currentScenario
        ? stageDone
          ? currentScenario.preview.replace(/\s+/g, " ").trim()
          : "Request in flight over encrypted channel…"
        : "No active request.";
      drawTruncatedText(ctx, clientHint, pad + 14, monY + monH + 60, clientW - 28);
      ctx.restore();

      // 2. CENTER: NETWORK CONDUIT (COMPUTER <-> ADCS SERVER)
      const netLeft = pad + clientW;
      const netRight = serverX;
      const netMidX = (netLeft + netRight) / 2;
      const yReq = panelY + 115;
      const yResp = panelY + 215;

      ctx.save();
      ctx.strokeStyle = "rgba(100, 116, 139, 0.45)";
      ctx.lineWidth = 2.5;
      ctx.beginPath();
      ctx.moveTo(netLeft + 4, yReq);
      ctx.lineTo(netRight - 4, yReq);
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(netLeft + 4, yResp);
      ctx.lineTo(netRight - 4, yResp);
      ctx.stroke();

      ctx.fillStyle = "#2dd4bf";
      ctx.font = "600 10px ui-monospace, monospace";
      ctx.textAlign = "center";
      ctx.fillText("REQUEST →", netMidX, yReq - 12);

      const respColor = currentScenario ? decisionColor(dec) : "#64748b";
      ctx.fillStyle = respColor;
      ctx.fillText(currentScenario ? `← ${dec}` : "← RESPONSE", netMidX, yResp + 20);

      // Gateway pill
      ctx.fillStyle = "#111d27";
      ctx.strokeStyle = "rgba(20, 184, 166, 0.45)";
      ctx.lineWidth = 1;
      drawRoundedRect(ctx, netMidX - 42, (yReq + yResp) / 2 - 14, 84, 28, 6);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = "#e2e8f0";
      ctx.font = "600 10px ui-monospace, monospace";
      ctx.fillText("TLS 1.3", netMidX, (yReq + yResp) / 2 + 4);

      // Animated Packet (Normal speed smooth travel)
      if (currentScenario) {
        const speedFactor = speed === 0.5 ? 0.45 : speed === 1 ? 0.75 : 1.35;
        packetProgress = (packetProgress + dt * speedFactor) % 1;

        if (activeStageIndex <= 2) {
          const px = netLeft + 8 + (netRight - netLeft - 16) * packetProgress;
          ctx.shadowColor = "#14b8a6";
          ctx.shadowBlur = 14;
          ctx.fillStyle = "#2dd4bf";
          ctx.beginPath();
          ctx.arc(px, yReq, 6, 0, Math.PI * 2);
          ctx.fill();
        } else if (activeStageIndex >= 4) {
          const px = netRight - 8 - (netRight - netLeft - 16) * packetProgress;
          ctx.shadowColor = respColor;
          ctx.shadowBlur = 14;
          ctx.fillStyle = respColor;
          ctx.beginPath();
          ctx.arc(px, yResp, 6, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      ctx.restore();

      // 3. RIGHT: INSIDE — ADCS DEFENSE SERVER
      ctx.save();
      ctx.fillStyle = "rgba(13, 22, 30, 0.94)";
      ctx.strokeStyle = "rgba(51, 65, 85, 0.9)";
      ctx.lineWidth = 1.2;
      drawRoundedRect(ctx, serverX, panelY, serverW, panelH, 10);
      ctx.fill();
      ctx.stroke();

      ctx.fillStyle = "#2dd4bf";
      ctx.font = "700 12px Inter, system-ui, sans-serif";
      ctx.textAlign = "left";
      ctx.fillText("INSIDE: ADCS DEFENSE SYSTEM (REAL ENGINE PIPELINE)", serverX + 16, panelY + 24);

      const stages = currentScenario?.stages ?? [
        { name: "Auth & Geo", status: "SKIP" as const, detail: "Ready" },
        { name: "Static RBAC", status: "SKIP" as const, detail: "Ready" },
        { name: "Feature + IF", status: "SKIP" as const, detail: "Ready" },
        { name: "Risk & Trust", status: "SKIP" as const, detail: "Ready" },
        { name: "Policy Router", status: "SKIP" as const, detail: "Ready" },
        { name: "Containment", status: "SKIP" as const, detail: "Ready" },
      ];

      // 2x3 grid of clear pipeline stages inside ADCS server
      const cols = 3;
      const gapX = 12;
      const gapY = 14;
      const innerPad = 16;
      const boxW = (serverW - innerPad * 2 - gapX * (cols - 1)) / cols;
      const boxH = 92;
      const startY = panelY + 40;

      stages.forEach((stage, i) => {
        const row = Math.floor(i / cols);
        const col = i % cols;
        const bx = serverX + innerPad + col * (boxW + gapX);
        const by = startY + row * (boxH + gapY);

        const isCurrent = currentScenario && i === activeStageIndex;
        const isReached = currentScenario && i <= activeStageIndex;
        const color = isReached ? STATUS_COLORS[stage.status] : "#334155";

        if (isCurrent) {
          const pulse = 0.4 + 0.35 * Math.sin(now / 220);
          ctx.save();
          ctx.strokeStyle = color;
          ctx.globalAlpha = pulse;
          ctx.lineWidth = 3;
          drawRoundedRect(ctx, bx - 4, by - 4, boxW + 8, boxH + 8, 11);
          ctx.stroke();
          ctx.restore();
        }

        ctx.fillStyle = isReached ? "#111d27" : "rgba(12, 19, 26, 0.7)";
        ctx.strokeStyle = color;
        ctx.lineWidth = isCurrent ? 2 : 1.2;
        drawRoundedRect(ctx, bx, by, boxW, boxH, 8);
        ctx.fill();
        ctx.stroke();

        ctx.fillStyle = isReached ? "#f8fafc" : "#94a3b8";
        ctx.font = "600 12px Inter, system-ui, sans-serif";
        ctx.textAlign = "left";
        drawTruncatedText(ctx, `${i + 1}. ${stage.name}`, bx + 10, by + 24, boxW - 20);

        ctx.fillStyle = isReached ? color : "#64748b";
        ctx.font = "700 10px ui-monospace, monospace";
        ctx.fillText(currentScenario ? (isReached ? stage.status : "PENDING") : "IDLE", bx + 10, by + 46);

        ctx.fillStyle = "#94a3b8";
        ctx.font = "400 11px Inter, system-ui, sans-serif";
        drawTruncatedText(ctx, stage.detail, bx + 10, by + 70, boxW - 20);
      });

      // Live Risk/Trust progress bar strip inside ADCS Server
      const barY = startY + 2 * (boxH + gapY) + 12;
      ctx.fillStyle = "#0b131b";
      ctx.strokeStyle = "rgba(51, 65, 85, 0.7)";
      ctx.lineWidth = 1;
      drawRoundedRect(ctx, serverX + innerPad, barY, serverW - innerPad * 2, 82, 8);
      ctx.fill();
      ctx.stroke();

      if (currentScenario) {
        const m = currentScenario.metrics;
        const meters = [
          { label: "Effective Risk", val: m.effective_risk, col: m.effective_risk >= 0.7 ? "#ef4444" : m.effective_risk >= 0.4 ? "#f59e0b" : "#2dd4bf" },
          { label: "Isolation Forest", val: m.anomaly_score, col: m.anomaly_score >= 0.8 ? "#fb7185" : m.anomaly_score >= 0.5 ? "#f59e0b" : "#2dd4bf" },
          { label: "User Trust", val: m.trust_score, col: m.trust_score >= 0.6 ? "#2dd4bf" : "#f59e0b" },
        ];
        const mWidth = (serverW - innerPad * 2 - 48) / 3;
        meters.forEach((mt, idx) => {
          const mx = serverX + innerPad + 14 + idx * (mWidth + 10);
          ctx.fillStyle = "#94a3b8";
          ctx.font = "600 11px Inter, system-ui, sans-serif";
          ctx.textAlign = "left";
          ctx.fillText(mt.label, mx, barY + 24);
          ctx.fillStyle = mt.col;
          ctx.font = "700 12px ui-monospace, monospace";
          ctx.textAlign = "right";
          ctx.fillText(mt.val.toFixed(2), mx + mWidth, barY + 24);

          ctx.fillStyle = "#1e293b";
          drawRoundedRect(ctx, mx, barY + 36, mWidth, 10, 5);
          ctx.fill();
          const fillW = Math.max(4, mWidth * Math.min(1, Math.max(0, mt.val)));
          ctx.fillStyle = mt.col;
          drawRoundedRect(ctx, mx, barY + 36, fillW, 10, 5);
          ctx.fill();
        });
        ctx.textAlign = "left";
        ctx.fillStyle = m.unblock_multiplier > 1.05 ? "#fbbf24" : "#94a3b8";
        ctx.font = "600 11px ui-monospace, monospace";
        ctx.fillText(
          `Unblock Safety Multiplier: ${m.unblock_multiplier.toFixed(2)}x   •   Raw Risk: ${m.raw_risk.toFixed(2)}`,
          serverX + innerPad + 14,
          barY + 68,
        );
      } else {
        ctx.fillStyle = "#64748b";
        ctx.font = "500 12px Inter, system-ui, sans-serif";
        ctx.textAlign = "center";
        ctx.fillText("Real-time Risk, Isolation Forest & Trust telemetry will appear here", serverX + serverW / 2, barY + 46);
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
        description="Computer-to-computer interactive visualization showing user actions outside and real ADCS defense engine processing inside."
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
                  onClick={() => setSpeed((s) => (s === 0.5 ? 1 : s === 1 ? 2 : 0.5))}
                >
                  {speed === 0.5 ? "0.5x Slow" : speed === 1 ? "1x Normal" : "2x Fast"}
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
      <div className="grid gap-6 xl:grid-cols-4">
        <Card className="p-4 xl:col-span-3">
          <div className="overflow-x-auto rounded-lg border border-[color:var(--color-border-subtle)]">
            <canvas ref={canvasRef} className="block h-[430px] w-full min-w-[760px]" />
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
                    className={`rounded border p-2.5 text-left text-xs transition-colors ${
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
                    <p className="mt-1 text-[11px] text-[color:var(--color-text-muted)]">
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
              <p>
                Choose any situation above or click <strong>Run Full Demo</strong> to inspect real-time computer-to-computer risk, Isolation Forest, trust, and deception outputs.
              </p>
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
