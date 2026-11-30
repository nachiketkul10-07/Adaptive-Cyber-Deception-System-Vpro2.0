import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { CreateUserDialog } from "./CreateUserDialog";

const { mutateAsyncMock } = vi.hoisted(() => ({ mutateAsyncMock: vi.fn() }));
vi.mock("@/features/users/useUsers", () => ({
  useCreateUser: () => ({ mutateAsync: mutateAsyncMock, isPending: false }),
}));

beforeEach(() => {
  mutateAsyncMock.mockReset();
  mutateAsyncMock.mockResolvedValue({
    user_id: "ADCS-U-000041",
    username: "new-analyst",
    temporary_password: "one-time-test-secret",
    mfa_secret: "JBSWY3DPEHPK3PXP",
    mfa_provisioning_uri: "otpauth://totp/ADCS%20System:new-analyst?secret=JBSWY3DPEHPK3PXP&issuer=ADCS%20System",
  });
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = true; },
  });
  Object.defineProperty(HTMLDialogElement.prototype, "close", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = false; },
  });
});

describe("CreateUserDialog", () => {
  it("sends the configured identity, MFA, sensitivity and resource scope to the create API", async () => {
    render(<CreateUserDialog open onClose={vi.fn()} />);

    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "new-analyst" } });
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "New Analyst" } });
    fireEvent.change(screen.getByLabelText("Email (optional)"), { target: { value: "analyst@example.test" } });
    fireEvent.change(screen.getByLabelText("Role"), { target: { value: "ANALYST" } });
    fireEvent.change(screen.getByLabelText("Department"), { target: { value: "Security" } });
    fireEvent.change(screen.getByLabelText("Device"), { target: { value: "managed-laptop" } });
    fireEvent.change(screen.getByLabelText("Location"), { target: { value: "HQ-East" } });
    fireEvent.change(screen.getByLabelText("Sensitivity ceiling (0–1)"), { target: { value: "0.45" } });
    fireEvent.change(screen.getByLabelText("Permitted resource scope"), { target: { value: "DEPARTMENT" } });
    fireEvent.click(screen.getByRole("button", { name: "Add user" }));

    await waitFor(() => expect(mutateAsyncMock).toHaveBeenCalledWith({
      username: "new-analyst",
      full_name: "New Analyst",
      email: "analyst@example.test",
      role: "ANALYST",
      department: "Security",
      device: "managed-laptop",
      location: "HQ-East",
      sensitivity_ceiling: 0.45,
      resource_scope: "DEPARTMENT",
      mfa_required: true,
    }));
    expect(await screen.findByText("ADCS-U-000041")).toBeInTheDocument();
  });

  it("shows a QR code and temporary password after successful creation", async () => {
    render(<CreateUserDialog open onClose={vi.fn()} />);

    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "new-analyst" } });
    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "New Analyst" } });
    fireEvent.change(screen.getByLabelText("Department"), { target: { value: "Security" } });
    fireEvent.change(screen.getByLabelText("Device"), { target: { value: "laptop" } });
    fireEvent.change(screen.getByLabelText("Location"), { target: { value: "HQ" } });
    fireEvent.click(screen.getByRole("button", { name: "Add user" }));

    // Should show temp password
    expect(await screen.findByText("one-time-test-secret")).toBeInTheDocument();
    // Should render the QR code SVG
    expect(screen.getByRole("img", { name: /MFA QR code/i })).toBeInTheDocument();
    // Should show MFA setup instructions
    expect(screen.getAllByText(/Google Authenticator/)[0]).toBeInTheDocument();
  });
});
