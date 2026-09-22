"""Mathematical cyclical encodings and one-hot validation."""

import math


def encode_hour(hour):
    if not isinstance(hour,int) or not 0<=hour<=23: raise ValueError("hour must be 0..23")
    return math.sin(2*math.pi*hour/24),math.cos(2*math.pi*hour/24)


def encode_weekday(weekday):
    if not isinstance(weekday,int) or not 0<=weekday<=6: raise ValueError("weekday must be Monday=0 through Sunday=6")
    return math.sin(2*math.pi*weekday/7),math.cos(2*math.pi*weekday/7)


def validate_one_hot(values,name):
    if any(value not in (0,1) for value in values): raise ValueError(f"{name} contains non-binary values")
    if sum(values)!=1: raise ValueError(f"{name} must contain exactly one active value")
