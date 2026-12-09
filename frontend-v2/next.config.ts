import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Круглый значок «N» режима разработки перекрывал аватар в левом нижнем углу; в рабочей сборке его нет
  devIndicators: false,
};

export default nextConfig;
