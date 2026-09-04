from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.database import CompositionConfig
from app.schemas.composition import CompositionConfigRequest, CompositionConfigResponse

router = APIRouter()


@router.post("/configure", response_model=CompositionConfigResponse)
def configure(request: CompositionConfigRequest, db: Session = Depends(get_db)):
    config = CompositionConfig(
        template_id=request.templateId,
        dataset_id=request.datasetId,
        rule_set_id=request.ruleSetId,
        paper_config=request.paperConfig.model_dump(),
        font_config=request.fontConfig.model_dump(),
        composition_settings=request.compositionSettings.model_dump(),
        output_formats=request.outputFormats,
        include_report_file=request.includeReportFile,
        output_filename_template=request.outputFilenameTemplate,
        date_format=request.dateFormat,
        currency_decimal_places=request.currencyDecimalPlaces,
        currency_thousands_separator=request.currencyThousandsSeparator,
        currency_symbol=request.currencySymbol,
    )
    db.add(config)
    db.commit()
    db.refresh(config)

    return CompositionConfigResponse(
        compositionConfigId=config.id,
        configurationValid=True,
        readyForGeneration=True,
    )
