# Task 2: Nautilus

namespace is `gilpin-lab` (task says aiea-auditors but they spread auditors across namespaces). run everything from this folder

## access
- log in at https://nrp.ai with ucsc
- ask on discord to get added to a namespace
- `kubectl get pods` → "No resources found" means it works

## PVC
```bash
kubectl apply -f pvc.yaml
kubectl get pvc askinder-task2     # wait for Bound
```

## deployment (train by hand)
```bash
kubectl apply -f deployment.yaml
POD=$(kubectl get pods -l app=askinder-task2 -o jsonpath='{.items[0].metadata.name}')
kubectl cp cifar10train.py $POD:/data/cifar10train.py
kubectl exec -it $POD -- bash
  pip install matplotlib && python cifar10train.py    # should say Device: cuda:0
kubectl delete -f deployment.yaml   # dont leave it running, it holds the gpu
```

## job (runs and stops by itself)
```bash
kubectl apply -f job.yaml           # deployment has to be gone first, pvc is ReadWriteOnce
kubectl logs -f job/askinder-task2-job
kubectl delete -f job.yaml
```

## results
- deployment: 888s, 54% (most of the time was downloading the dataset)
- job: 184s, 54% (dataset already on the pvc)
- logs: deployment_train.log, job_train.log

## if stuff breaks
- auth errors → `curl -fsSL -o ~/.kube/config https://nrp.ai/config` then set the namespace again
- pod stuck Pending → `kubectl describe pod $POD`, usually waiting for a gpu
- Multi-Attach error → old pod still has the pvc, delete it first
