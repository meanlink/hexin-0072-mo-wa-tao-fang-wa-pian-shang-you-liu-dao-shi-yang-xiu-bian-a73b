from statistics import mean,stdev


def features(near,far):
    return [abs(near[-1]-far[0]),abs(mean(near)-mean(far)),
            near[-1]-near[0],far[-1]-far[0],stdev(near),stdev(far)]
