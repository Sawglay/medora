import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Slip } from "./components/Slip";
import { LangProvider } from "./contexts/LangContext";
import { strings } from "./contexts/strings";
import { api, ApiError } from "./services/api";

const data = { code: "APT-2026-000001", date: "2026-12-07", time: "09:30", doctor: "Dr. A", department: "Cardiology", patient: "Mali", patientCode: "MDR-000001" };

describe("strings", () => {
  it("has English and Thai for every key", () => {
    Object.entries(strings).forEach(([key, [en, th]]) => { expect(en, key).toBeTruthy(); expect(th, key).toBeTruthy(); });
  });
});

describe("Slip", () => {
  it("shows the appointment ID, patient and time", () => {
    render(<LangProvider><Slip data={data} /></LangProvider>);
    expect(screen.getByText("APT-2026-000001")).toBeInTheDocument();
    expect(screen.getByText("MDR-000001")).toBeInTheDocument();
    expect(screen.getByText("09:30")).toBeInTheDocument();
  });
});

describe("api", () => {
  it("turns error bodies into ApiError with both languages", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { code: "slot_unavailable", message: "gone", message_th: "ไม่ว่าง", details: { alternatives: [] } } }), { status: 409 })));
    await expect(api("/x")).rejects.toMatchObject({ status: 409, code: "slot_unavailable", messageTh: "ไม่ว่าง" });
  });
  it("announces an expired session", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ error: { code: "session_expired", message: "x", message_th: "y" } }), { status: 401 })));
    const heard = vi.fn();
    window.addEventListener("medora:session-expired", heard);
    await expect(api("/x")).rejects.toBeInstanceOf(ApiError);
    await waitFor(() => expect(heard).toHaveBeenCalled());
  });
  it("reports an unreachable server clearly", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed")));
    await expect(api("/x")).rejects.toMatchObject({ code: "network" });
  });
});
