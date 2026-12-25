from pydantic import BaseModel,ConfigDict

class RestaurentRead(BaseModel):
    model_config=ConfigDict(from_attributes=True)

    id:str
    name:str
    city:str
    cuisine:str
    description:str
    lat:float
    lng:float
    rating:float
    open_hours:str
    is_open:bool
    price_band:int

class DishRead(BaseModel):
    model_config=ConfigDict(from_attributes=True)

    id:str
    restaurent_id:str
    name:str
    veg_type:str
    jain_friendly:bool
    spice_level:int
    allergens:list[str]
    price:int
    prep_minutes:int
    rating:float

class RestaurentSearchResponse(BaseModel):
    items:list[RestaurentRead]
    total:int
    page:int
    page_size:int

class RestaurentMenuResponse(BaseModel):
    restaurent:RestaurentRead
    items:list[DishRead]
    totals:int

