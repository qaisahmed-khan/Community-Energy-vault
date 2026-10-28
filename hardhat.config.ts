import { defineConfig } from "hardhat/config";
import toolbox from "@nomicfoundation/hardhat-toolbox-viem";
export default defineConfig({
  plugins: [toolbox],
  solidity: { version: "0.8.28", settings: { optimizer: { enabled: true, runs: 200 }, evmVersion: "paris", viaIR: true } },
  networks: { default: { type: "edr-simulated", chainType: "l1", chainId: 31337 }, localhost: { type: "http", chainType: "l1", url: "http://127.0.0.1:8545" } }
});
