from fastapi import APIRouter

from app.api.v1.endpoints import (
    business_rules, composition, composition_config, data_validation,
    field_mapping, master_data, qa, template_pdf,
)

api_router = APIRouter()
api_router.include_router(master_data.router, prefix="/master-data", tags=["Master Data"])
api_router.include_router(template_pdf.router, prefix="/template-pdf", tags=["Template PDF"])
api_router.include_router(field_mapping.router, prefix="/field-mapping", tags=["Field Mapping"])
api_router.include_router(business_rules.router, prefix="/business-rules", tags=["Business Rules"])
api_router.include_router(data_validation.router, prefix="/data-validation", tags=["Data Validation"])
api_router.include_router(composition_config.router, prefix="/composition", tags=["Composition Config"])
api_router.include_router(composition.router, prefix="/composition", tags=["Composition"])
api_router.include_router(qa.router, prefix="/qa", tags=["QA"])
