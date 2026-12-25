from pydantic import BaseModel,ConfigDict

class RestaurantRead(BaseModel):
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
    restaurant_id:str
    name:str
    veg_type:str
    jain_friendly:bool
    spice_level:int
    allergens:list[str]
    price:int
    prep_minutes:int
    rating:float

class RestaurantSearchResponse(BaseModel):
    items:list[RestaurantRead]
    total:int
    page:int
    page_size:int

class RestaurantMenuResponse(BaseModel):
    restaurant:RestaurantRead
    items:list[DishRead]
    totals:int

