import pandas as pd
import deskui as st
import numpy as np
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
from scipy.stats import chi2_contingency


def compare(weeks, comparison, prediction):
    st.caption("扩展实验使用过去四周作特征，至少积累 12 个训练样本。每一轮都用此前数据重新拟合。")
    if len(comparison)<=12:
        st.info("请提供至少 17 个完整周。")
        return
    result, future = fit_models(tuple(weeks), comparison, prediction)
    st.caption(f"四种方法共用 {len(result)} 个回测周。误差单位为元，数值越低越好。")
    metrics = []
    for method in future:
        diff = result[method]-result["实际支出"]
        metrics.append({"方法":method,"MAE":diff.abs().mean(),"RMSE":np.sqrt((diff**2).mean()),"下一周估计":future[method]})
    import visuals
    visuals.models(result,metrics)
    st.download_button("下载四模型回测",result.to_csv(index=False).encode("utf-8-sig"),"四模型回测.csv")


@st.cache_data(scope="session",max_entries=2,show_spinner="正在按周训练并检验两种模型…")
def fit_models(weeks, comparison, prediction):
    y = comparison["实际支出"].to_numpy()
    # First four weekly totals are not available in the comparison table.
    full = np.array(weeks)
    x = np.lib.stride_tricks.sliding_window_view(full,4)
    result = comparison.iloc[12:].copy()
    future = dict(prediction)
    for name, model in [("线性回归",LinearRegression()),("随机森林",RandomForestRegressor(n_estimators=40,min_samples_leaf=2,random_state=42))]:
        estimates = []
        for i in range(12,len(y)+1):
            model.fit(x[:i], y[:i])
            estimates.append(max(0,round(model.predict(x[i:i+1])[0],2)))
        result[name] = estimates[:-1]
        future[name] = estimates[-1]
    return result, future
