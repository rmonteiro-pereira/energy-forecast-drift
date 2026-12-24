import { expect, it } from "vitest";

import pageSource from "../index.html?raw";

const PUBLIC_FILES = Object.keys(import.meta.glob("../public/*"));

it("links a 32 px, a vector and a home-screen icon, and ships the three files", () => {
  const page = new DOMParser().parseFromString(pageSource, "text/html");
  const links = [...page.querySelectorAll('link[rel="icon"], link[rel="apple-touch-icon"]')].map((link) => link.getAttribute("href") ?? "");
  expect(links).toEqual(["./favicon-32.png", "./favicon.svg", "./apple-touch-icon.png"]);
  for (const link of links) {
    expect(PUBLIC_FILES).toContain(link.replace("./", "../public/"));
  }
});
