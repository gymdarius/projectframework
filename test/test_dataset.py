import pickle
import numpy
path='../data/processed_global_dataset.pkl' #path='/root/……/aus_openface.pkl' pkl文件所在路径
import json


f=open(path,'rb')
data=pickle.load(f)
print(data)