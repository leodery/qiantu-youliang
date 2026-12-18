package cn.qiantu.pocket;

import java.util.*;

class Models {
  static double[] predict(double[] w, int t) {
    double[] p = {w[t - 1], 0, 0, 0, 0};
    for (int j = t - 4; j < t; j++) p[1] += w[j] / 4;
    double[] sorted=Arrays.copyOfRange(w,t-4,t);
    Arrays.sort(sorted);
    p[4]=(sorted[1]+sorted[2])/2;
    int n = t - 4;
    double[][] a = new double[5][6];
    for (int i = 4; i < t; i++)
      for (int j = 0; j < 5; j++)
        for (int k = 0; k <= 5; k++)
          a[j][k] += (j == 4 ? 1 : w[i - 4 + j]) * (k == 4 ? 1 : k == 5 ? w[i] : w[i - 4 + k]);
    // Ridge penalty scaled by historical variance. Intercept is unpenalized.
    double varianceSum=0;
    for(int j=0;j<4;j++) varianceSum+=Math.max(0,a[j][j]-a[j][4]*a[j][4]/n);
    for(int j=0;j<4;j++) a[j][j]+=Math.max(1e-5,varianceSum/8);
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
    if(!Double.isFinite(p[2]) || p[2]<0) p[2]=p[1];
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

}
