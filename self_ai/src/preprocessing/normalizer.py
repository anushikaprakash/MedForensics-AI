"""From-scratch training-only min-max normalization."""

import numpy as np


class TrainOnlyMinMax:
    def __init__(self,feature_names):
        self.feature_names=list(feature_names);self.parameters=None;self.fitted_on=None

    def fit(self,training_values,partition="train"):
        if partition!="train": raise ValueError("normalization may be fitted on the training partition only")
        if self.parameters is not None: raise RuntimeError("normalizer is already fitted")
        values=np.asarray(training_values,dtype=np.float64)
        if values.ndim!=2 or values.shape[1]!=len(self.feature_names): raise ValueError("normalizer input shape mismatch")
        if not np.isfinite(values).all(): raise ValueError("normalizer input must be finite")
        minimum=values.min(axis=0);maximum=values.max(axis=0)
        self.parameters={name:{"train_min_after_log1p":float(minimum[i]),"train_max_after_log1p":float(maximum[i]),"constant":bool(maximum[i]==minimum[i])} for i,name in enumerate(self.feature_names)}
        self.fitted_on="training partition only";return self

    def transform(self,values):
        if self.parameters is None: raise RuntimeError("normalizer is not fitted")
        array=np.asarray(values,dtype=np.float64).copy()
        for index,name in enumerate(self.feature_names):
            low=self.parameters[name]["train_min_after_log1p"];high=self.parameters[name]["train_max_after_log1p"]
            array[:,index]=0.0 if high==low else (array[:,index]-low)/(high-low)
        return array

    def out_of_range(self,values):
        array=np.asarray(values,dtype=np.float64);result={}
        for index,name in enumerate(self.feature_names):
            low=self.parameters[name]["train_min_after_log1p"];high=self.parameters[name]["train_max_after_log1p"]
            result[name]={"below_train_min":int((array[:,index]<low).sum()),"above_train_max":int((array[:,index]>high).sum())}
        return result
