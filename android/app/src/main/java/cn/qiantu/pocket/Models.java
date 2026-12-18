package cn.qiantu.pocket;

import java.util.*;

class Models {
  static double[] predict(double[] w, int t) {
    double[] p = {w[t - 1], 0, 0, 0};
    for (int j = t - 4; j < t; j++) p[1] += w[j] / 4;
    int n = t - 4;
    double[][] a = new double[5][6];
    for (int i = 4; i < t; i++)
      for (int j = 0; j < 5; j++)
        for (int k = 0; k <= 5; k++)
          a[j][k] += (j == 4 ? 1 : w[i - 4 + j]) * (k == 4 ? 1 : k == 5 ? w[i] : w[i - 4 + k]);
    for (int j = 0; j < 5; j++) {
      int b = j;
      for (int i = j + 1; i < 5; i++) if (Math.abs(a[i][j]) > Math.abs(a[b][j])) b = i;
      double[] tmp = a[b];
      a[b] = a[j];
      a[j] = tmp;
      double pivot = a[j][j];
      if (Math.abs(pivot) < 1e-9) continue;
      for (int k = j; k <= 5; k++) a[j][k] /= pivot;
      for (int i = 0; i < 5; i++)
        if (i != j) {
          double m = a[i][j];
          for (int k = j; k <= 5; k++) a[i][k] -= m * a[j][k];
        }
    }
    for (int i = 0; i < 5; i++)
      if (Math.abs(a[i][i] - 1) < 1e-6) p[2] += a[i][5] * (i == 4 ? 1 : w[t - 4 + i]);
    p[2] = Math.max(0, p[2]);
    Random random = new Random(42);
    for (int i = 0; i < 40; i++) {
      Integer[] ids = new Integer[n];
      for (int j = 0; j < n; j++) ids[j] = 4 + random.nextInt(n);
      p[3] += tree(w, t, ids) / 40;
    }
    return p;
  }

  static double tree(double[] w, int t, Integer[] ids) {
    int n = ids.length;
    double sum = 0;
    for (int i : ids) sum += w[i];
    double best = sum * sum / n + 1e-8;
    Integer[] branch = null;
    for (int j = 1; j <= 4; j++) {
      final int f = j;
      Arrays.sort(ids, (a, b) -> Double.compare(w[a - f], w[b - f]));
      double left = 0;
      for (int i = 1; i <= n - 2; i++) {
        left += w[ids[i - 1]];
        double x = w[ids[i - 1] - j], y = w[ids[i] - j];
        if (i < 2 || x == y) continue;
        double score = left * left / i + (sum - left) * (sum - left) / (n - i);
        if (score > best) {
          best = score;
          branch = w[t - j] <= (x + y) / 2 ? Arrays.copyOf(ids, i) : Arrays.copyOfRange(ids, i, n);
        }
      }
    }
    return branch == null ? sum / n : tree(w, t, branch);
  }

  static double dist(double[] a, double[] b) {
    double d = 0;
    for (int i = 0; i < a.length; i++) {
      double v = a[i] - b[i];
      d += v * v;
    }
    return d;
  }

  static class Groups {
    int[] labels, count;
    double score, inertia = Double.POSITIVE_INFINITY;
    double[][] means;

    Groups(double[][] x, double[][] raw, int k) {
      int n = x.length;
      Random r = new Random(42);
      for (int run = 0; run < 10; run++) {
        double[][] centers = new double[k][];
        centers[0] = x[r.nextInt(n)];
        double[] sq = new double[n];
        Arrays.fill(sq, Double.MAX_VALUE);
        for (int j = 1; j < k; j++) {
          double total = 0;
          for (int i = 0; i < n; i++) {
            sq[i] = Math.min(sq[i], dist(x[i], centers[j - 1]));
            total += sq[i];
          }
          double pick = r.nextDouble() * total;
          int ix = 0;
          while (ix < n - 1 && (pick -= sq[ix]) >= 0) ix++;
          centers[j] = x[ix];
        }
        int[] g = new int[n], cnt = new int[k];
        Arrays.fill(g, -1);
        for (int iter = 0; iter < 100; iter++) {
          boolean change = false;
          double[][] next = new double[k][6];
          Arrays.fill(cnt, 0);
          for (int i = 0; i < n; i++) {
            int b = 0;
            for (int j = 1; j < k; j++) if (dist(x[i], centers[j]) < dist(x[i], centers[b])) b = j;
            if (g[i] != b) change = true;
            g[i] = b;
            cnt[b]++;
            for (int h = 0; h < 6; h++) next[b][h] += x[i][h];
          }
          for (int j = 0; j < k; j++)
            if (cnt[j] > 0) {
              for (int h = 0; h < 6; h++) next[j][h] /= cnt[j];
              centers[j] = next[j];
            }
          if (!change) break;
        }
        double cost = 0;
        for (int i = 0; i < n; i++) cost += dist(x[i], centers[g[i]]);
        if (cost < inertia && Arrays.stream(cnt).min().getAsInt() > 0) {
          inertia = cost;
          labels = g;
          count = cnt;
        }
      }
      if (labels == null) return;
      means = new double[k][6];
      for (int i = 0; i < n; i++) {
        int q = labels[i];
        for (int h = 0; h < 6; h++) means[q][h] += raw[i][h] / count[q];
        if (count[q] < 2) continue;
        double[] sums = new double[k];
        for (int j = 0; j < n; j++) sums[labels[j]] += Math.sqrt(dist(x[i], x[j]));
        double inner = sums[q] / (count[q] - 1), outer = Double.MAX_VALUE;
        for (int j = 0; j < k; j++) if (q != j) outer = Math.min(outer, sums[j] / count[j]);
        score += (outer - inner) / Math.max(1e-12, Math.max(inner, outer)) / n;
      }
    }
  }

  static class Survey {
    ArrayList<String> ids = new ArrayList<>();
    double[][] shares, points;
    double[] avg = new double[6];
    double hhi, spend;
    int[] budget = new int[2], over = new int[2];
    int skipped;
    ArrayList<Groups> groups = new ArrayList<>();
    int best;

    Survey(List<String[]> rows) {
      String[] h = rows.get(0);
      for (int j = 0; j < h.length; j++) h[j] = LedgerIO.norm(h[j]);
      Map<String, Integer> freq = new HashMap<>();
      for (int i = 1; i < rows.size(); i++) {
        String id = LedgerIO.field(h, rows.get(i), "编号");
        freq.put(id, freq.getOrDefault(id, 0) + 1);
      }
      ArrayList<double[]> data = new ArrayList<>();
      for (int i = 1; i < rows.size(); i++) {
        String[] r = rows.get(i);
        String id = LedgerIO.field(h, r, "编号"),
            b = LedgerIO.field(h, r, "做预算"),
            o = LedgerIO.field(h, r, "超支");
        if (id.isEmpty() || freq.get(id) != 1 || !b.matches("是|否") || !o.matches("是|否")) continue;
        double[] v = new double[6];
        double sum = 0;
        try {
          for (int j = 0; j < 6; j++) {
            v[j] = Double.parseDouble(LedgerIO.field(h, r, LedgerIO.cats[j]));
            if (v[j] < 0) throw new Exception();
            sum += v[j];
          }
        } catch (Exception e) {
          continue;
        }
        if (!(sum > 0 && sum < 1e10)) continue;
        for (int j = 0; j < 6; j++) {
          v[j] /= sum;
          avg[j] += v[j];
          hhi += v[j] * v[j];
        }
        spend += sum;
        int idx = b.equals("是") ? 0 : 1;
        budget[idx]++;
        if (o.equals("是")) over[idx]++;
        ids.add(id);
        data.add(v);
      }
      int n = ids.size();
      skipped = rows.size() - 1 - n;
      if (n < 8 || n > 1000)
        throw new IllegalArgumentException("问卷需 8 至 1000 个有效编号，请核对六类金额、做预算和超支列");
      hhi /= n;
      spend /= n;
      shares = data.toArray(new double[0][]);
      double[][] x = new double[n][6];
      for (int j = 0; j < 6; j++) {
        avg[j] /= n;
        double s = 0;
        for (int i = 0; i < n; i++) {
          double v = shares[i][j] - avg[j];
          s += v * v;
        }
        for (int i = 0; i < n; i++)
          x[i][j] = (shares[i][j] - avg[j]) / Math.max(1e-10, Math.sqrt(s / n));
      }
      for (int k = 2; k <= 6; k++) {
        Groups g = new Groups(x, shares, k);
        if (g.labels == null) break;
        groups.add(g);
        if (g.score > groups.get(best).score) best = groups.size() - 1;
      }
      if (groups.isEmpty()) throw new IllegalArgumentException("至少需要两种不同的支出结构");
      points = new double[n][2];
      for (int d = 0; d < 2; d++) {
        double[] v = {1, 2, 4, 8, 16, 32};
        for (int it = 0; it < 100; it++) {
          double[] next = new double[6];
          for (double[] row : x) {
            double dot = 0;
            for (int j = 0; j < 6; j++) dot += row[j] * v[j];
            for (int j = 0; j < 6; j++) next[j] += row[j] * dot;
          }
          double scale = Math.sqrt(dist(next, new double[6]));
          for (int j = 0; j < 6; j++) v[j] = next[j] / Math.max(1e-10, scale);
        }
        for (int i = 0; i < n; i++) {
          for (int j = 0; j < 6; j++) points[i][d] += v[j] * x[i][j];
          for (int j = 0; j < 6; j++) x[i][j] -= points[i][d] * v[j];
        }
      }
    }
  }
}
