import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { EditUserDialog } from "./EditUserDialog";
import type { SystemUser } from "@/types/api";

const { updateMock } = vi.hoisted(() => ({ updateMock: vi.fn() }));
vi.mock("@/api/endpoints", () => ({ usersApi: { update: updateMock } }));

beforeEach(() => {
  updateMock.mockReset();
  updateMock.mockResolvedValue({ message: "User updated", user_id: 13 });
  Object.defineProperty(HTMLDialogElement.prototype, "showModal", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = true; },
  });
  Object.defineProperty(HTMLDialogElement.prototype, "close", {
    configurable: true,
    value(this: HTMLDialogElement) { this.open = false; },
  });
});

describe("EditUserDialog", () => {
  it("submits editable identity and resource-policy fields to the admin update route", async () => {
    const user: SystemUser = {
      id: 13,
      user_id: "ADCS-U-000013",
      username: "employee-13",
      full_name: "Employee Thirteen",
      email: "employee13@example.test",
      role: "USER",
      department: "Research",
      device: "managed-laptop",
      location: "HQ",
      account_status: "ACTIVE",
      must_change_password: false,
      sensitivity_ceiling: 1,
      resource_scope: "ALL",
    };
    const onClose = vi.fn();
    const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={queryClient}>
        <EditUserDialog user={user} open onClose={onClose} />
      </QueryClientProvider>,
    );

    fireEvent.change(screen.getByLabelText("Full name"), { target: { value: "Research Analyst" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "analyst@example.test" } });
    fireEvent.change(screen.getByLabelText("Role"), { target: { value: "ANALYST" } });
    fireEvent.change(screen.getByLabelText("Department"), { target: { value: "Security" } });
    fireEvent.change(screen.getByLabelText("Sensitivity ceiling (0–1)"), { target: { value: "0.4" } });
    fireEvent.change(screen.getByLabelText("Permitted resource scope"), { target: { value: "DEPARTMENT" } });
    fireEvent.click(screen.getByLabelText("Require a password change at next sign-in"));
    fireEvent.click(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => expect(updateMock).toHaveBeenCalledWith(13, {
      full_name: "Research Analyst",
      email: "analyst@example.test",
      role: "ANALYST",
      department: "Security",
      device: "managed-laptop",
      location: "HQ",
      sensitivity_ceiling: 0.4,
      resource_scope: "DEPARTMENT",
      must_change_password: true,
    }));
    await waitFor(() => expect(onClose).toHaveBeenCalledOnce());
  });
});
