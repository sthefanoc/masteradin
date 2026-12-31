export default {
  async redirects() {
    return [{ source: "/", destination: "/en", permanent: false }];
  },
  async rewrites() {
    return [{ source: "/api/:path*", destination: "http://api:8000/api/:path*" }];
  },
};
