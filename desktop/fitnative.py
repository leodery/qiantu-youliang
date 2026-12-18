import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.ensemble import RandomForestRegressor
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
