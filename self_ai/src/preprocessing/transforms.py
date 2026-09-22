"""Explicit scalar transforms."""

import math


def log1p_nonnegative(value):
    if isinstance(value,bool) or not isinstance(value,(int,float)) or value<0: raise ValueError("log1p input must be a non-negative number")
    return math.log1p(value)
