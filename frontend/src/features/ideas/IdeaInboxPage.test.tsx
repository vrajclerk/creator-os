import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { describe, expect, it, vi } from "vitest";
import { IdeaInboxPage } from "./IdeaInboxPage";

describe("IdeaInboxPage", () => {
  it("renders idea intake form and captured ideas heading", () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({ items: [], total: 0 }),
      })
    );

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <IdeaInboxPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(screen.getByRole("heading", { name: "Idea Inbox" })).toBeInTheDocument();
    expect(screen.getByLabelText("Input Type")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add to Inbox" })).toBeInTheDocument();
  });
});
