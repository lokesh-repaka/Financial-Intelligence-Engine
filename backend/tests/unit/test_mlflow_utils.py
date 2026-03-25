import pytest
from unittest.mock import MagicMock, patch
from ml_training.mlflow_utils import MLflowRun

@patch("mlflow.start_run")
@patch("mlflow.set_tracking_uri")
@patch("mlflow.set_experiment")
@patch("mlflow.end_run")
def test_mlflow_run_context_manager(mock_end, mock_set_exp, mock_set_uri, mock_start):
    mock_run = MagicMock()
    mock_start.return_value = mock_run
    
    with MLflowRun(model_name="test_model", tags={"env": "test"}) as run:
        assert mock_set_uri.called
        assert mock_set_exp.called
        assert mock_start.called
        
    assert mock_end.called

@patch("mlflow.log_params")
@patch("mlflow.log_metrics")
@patch("mlflow.log_artifact")
def test_mlflow_run_logging(mock_artifact, mock_metrics, mock_params):
    # We need to mock start_run to avoid actual network calls
    with patch("mlflow.start_run"), patch("mlflow.set_tracking_uri"), patch("mlflow.set_experiment"), patch("mlflow.end_run"):
        with MLflowRun(model_name="test_model") as run:
            run.log_params({"p1": 1})
            run.log_metrics({"m1": 0.5})
            run.log_artifact("test.txt")
            
            mock_params.assert_called_with({"p1": 1})
            mock_metrics.assert_called_with({"m1": 0.5})
            mock_artifact.assert_called_with("test.txt", None)

@patch("mlflow.sklearn.log_model")
@patch("mlflow.pytorch.log_model")
def test_mlflow_run_log_model(mock_pytorch, mock_sklearn):
    with patch("mlflow.start_run"), patch("mlflow.set_tracking_uri"), patch("mlflow.set_experiment"), patch("mlflow.end_run"):
        with MLflowRun(model_name="test_model") as run:
            # Test sklearn
            mock_sk_model = MagicMock()
            run.log_model(mock_sk_model, flavor="sklearn", artifact_path="sk_path", registered_model_name="SKModel")
            mock_sklearn.assert_called_once_with(sk_model=mock_sk_model, artifact_path="sk_path", registered_model_name="SKModel")
            
            # Test pytorch
            mock_pt_model = MagicMock()
            run.log_model(mock_pt_model, flavor="pytorch", artifact_path="pt_path", registered_model_name="PTModel")
            mock_pytorch.assert_called_once_with(pytorch_model=mock_pt_model, artifact_path="pt_path", registered_model_name="PTModel")
            
            # Test invalid flavor
            with pytest.raises(ValueError):
                run.log_model(mock_sk_model, flavor="invalid", artifact_path="path")
