import { afterEach, describe, expect, it, vi } from "vitest";
import { filesApi } from "./endpoints";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("filesApi.upload", () => {
  it("sends multipart data with CSRF and leaves the content type to the browser", async () => {
    const fetchMock = vi.fn()
      .mockResolvedValueOnce(new Response(JSON.stringify({ csrf_token: "csrf-test" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }))
      .mockResolvedValueOnce(new Response(JSON.stringify({
        message: "File uploaded and registered successfully",
        filename: "demo.txt",
        resource_id: "ADCS-F-000001",
      }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }));
    vi.stubGlobal("fetch", fetchMock);
    const file = new File(["synthetic contents"], "demo.txt", { type: "text/plain" });

    await filesApi.upload({
      file,
      owner_department: "Finance",
      sensitivity: 0.5,
      access_scope: "ALL",
    });

    expect(fetchMock).toHaveBeenCalledTimes(2);
    const [url, options] = fetchMock.mock.calls[1] as [string, RequestInit];
    expect(url).toContain("/files/upload");
    expect(options.credentials).toBe("include");
    expect(options.headers).toEqual({ "X-ADCS-CSRF": "csrf-test" });
    expect(options.body).toBeInstanceOf(FormData);
    expect((options.body as FormData).get("file")).toMatchObject({ name: "demo.txt" });
    expect((options.body as FormData).get("sensitivity")).toBe("0.5");
  });
});
