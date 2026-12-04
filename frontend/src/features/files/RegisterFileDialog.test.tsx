import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { RegisterFileDialog } from "./RegisterFileDialog";

const { uploadMutateAsyncMock, registerMutateAsyncMock } = vi.hoisted(() => ({
  uploadMutateAsyncMock: vi.fn(),
  registerMutateAsyncMock: vi.fn(),
}));
vi.mock("@/features/files/useFiles", () => ({
  useUploadFile: () => ({ mutateAsync: uploadMutateAsyncMock, isPending: false }),
  useRegisterFile: () => ({ mutateAsync: registerMutateAsyncMock, isPending: false }),
}));

beforeEach(() => {
  uploadMutateAsyncMock.mockReset();
  uploadMutateAsyncMock.mockResolvedValue({ filename: "demo.txt", resource_id: "ADCS-F-000001" });
  registerMutateAsyncMock.mockReset();
  registerMutateAsyncMock.mockResolvedValue({ filename: "existing.txt", resource_id: "ADCS-F-000002" });
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = true; },
  });
  Object.defineProperty(HTMLDialogElement.prototype, "close", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = false; },
  });
});

describe("RegisterFileDialog", () => {
  it("uploads the selected file with its access metadata", async () => {
    render(<RegisterFileDialog open onClose={vi.fn()} />);
    const file = new File(["synthetic contents"], "demo.txt", { type: "text/plain" });

    fireEvent.change(screen.getByLabelText("File"), { target: { files: [file] } });
    fireEvent.change(screen.getByLabelText("Owner department"), { target: { value: "Finance" } });
    fireEvent.change(screen.getByLabelText("Sensitivity (0.0–1.0)"), { target: { value: "0.75" } });
    fireEvent.change(screen.getByLabelText("Access scope"), { target: { value: "ROLE:ANALYST" } });
    fireEvent.submit(document.getElementById("register-file-form")!);

    await waitFor(() => expect(uploadMutateAsyncMock).toHaveBeenCalledWith({
      file,
      owner_department: "Finance",
      sensitivity: 0.75,
      access_scope: "ROLE:ANALYST",
    }));
  });

  it("keeps the existing server-side file registration workflow available", async () => {
    render(<RegisterFileDialog open onClose={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Register existing file" }));
    fireEvent.change(screen.getByLabelText("Filename"), { target: { value: "already-on-server.txt" } });
    fireEvent.change(screen.getByLabelText("File type"), { target: { value: "txt" } });
    fireEvent.change(screen.getByLabelText("Owner department"), { target: { value: "IT" } });
    fireEvent.submit(document.getElementById("register-file-form")!);

    await waitFor(() => expect(registerMutateAsyncMock).toHaveBeenCalledWith({
      filename: "already-on-server.txt",
      owner_department: "IT",
      sensitivity: 0.5,
      file_type: "txt",
      access_scope: "ALL",
    }));
    expect(uploadMutateAsyncMock).not.toHaveBeenCalled();
  });
});
