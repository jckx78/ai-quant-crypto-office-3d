import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        obsidian: "#050814",
        navyPanel: "#0a1024",
        cyberCyan: "#00f0ff",
        cyberBlue: "#3b82f6",
        cyberPurple: "#8b5cf6",
        cyberGreen: "#10b981",
        cyberRed: "#ef4444",
        cyberAmber: "#f59e0b",
      },
    },
  },
  plugins: [],
};

export default config;
